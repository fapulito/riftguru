"""
Unit tests for store_clutch_moments Lambda handler.

Tests cover:
- Data type conversion (float to Decimal)
- DynamoDB write operations
- Query helper functions
- Error handling
"""

import pytest
import json
from decimal import Decimal
from unittest.mock import Mock, patch, MagicMock
from handler import (
    convert_to_decimal,
    store_clutch_moment,
    get_clutch_moments_by_match,
    get_top_clutch_moments_by_player,
    handler
)


class TestConvertToDecimal:
    """Test float to Decimal conversion for DynamoDB compatibility."""
    
    def test_convert_float(self):
        """Test converting a single float value."""
        result = convert_to_decimal(0.87)
        assert isinstance(result, Decimal)
        assert result == Decimal('0.87')
    
    def test_convert_dict_with_floats(self):
        """Test converting dictionary with float values."""
        data = {
            'impact_score': 0.87,
            'cost_usd': 0.00015,
            'name': 'test'
        }
        result = convert_to_decimal(data)
        assert isinstance(result['impact_score'], Decimal)
        assert isinstance(result['cost_usd'], Decimal)
        assert isinstance(result['name'], str)
    
    def test_convert_nested_dict(self):
        """Test converting nested dictionary structures."""
        data = {
            'features': {
                'position_score': 0.75,
                'kill_count': 3
            },
            'impact_score': 0.87
        }
        result = convert_to_decimal(data)
        assert isinstance(result['features']['position_score'], Decimal)
        assert isinstance(result['impact_score'], Decimal)
        assert result['features']['kill_count'] == 3
    
    def test_convert_list(self):
        """Test converting list with float values."""
        data = [0.5, 0.75, 1.0]
        result = convert_to_decimal(data)
        assert all(isinstance(x, Decimal) for x in result)


class TestStoreClutchMoment:
    """Test DynamoDB write operations."""
    
    @patch('handler.clutch_table')
    def test_store_success(self, mock_table):
        """Test successful storage of clutch moment."""
        mock_table.put_item.return_value = {}
        
        moment = {
            'match_id': 'TEST_123',
            'start_timestamp': 720000,
            'impact_score': 0.87,
            'narrative': 'Test narrative'
        }
        
        result = store_clutch_moment(moment)
        assert result is True
        assert mock_table.put_item.called
    
    @patch('handler.clutch_table')
    @patch('handler.time.sleep')
    def test_store_with_throttling_retry(self, mock_sleep, mock_table):
        """Test retry logic on DynamoDB throttling."""
        from botocore.exceptions import ClientError
        
        # First call fails with throttling, second succeeds
        mock_table.put_item.side_effect = [
            ClientError(
                {'Error': {'Code': 'ProvisionedThroughputExceededException'}},
                'PutItem'
            ),
            {}
        ]
        
        moment = {
            'match_id': 'TEST_123',
            'start_timestamp': 720000,
            'impact_score': 0.87
        }
        
        result = store_clutch_moment(moment)
        assert result is True
        assert mock_table.put_item.call_count == 2
        assert mock_sleep.called
    
    @patch('handler.clutch_table')
    def test_store_adds_created_at(self, mock_table):
        """Test that created_at timestamp is added."""
        mock_table.put_item.return_value = {}
        
        moment = {
            'match_id': 'TEST_123',
            'start_timestamp': 720000,
            'impact_score': 0.87
        }
        
        store_clutch_moment(moment)
        
        # Check that put_item was called with created_at
        call_args = mock_table.put_item.call_args
        item = call_args[1]['Item']
        assert 'created_at' in item


class TestQueryHelpers:
    """Test query helper functions."""
    
    @patch('handler.clutch_table')
    def test_get_clutch_moments_by_match(self, mock_table):
        """Test retrieving clutch moments by match_id."""
        mock_table.query.return_value = {
            'Items': [
                {
                    'match_id': 'TEST_123',
                    'start_timestamp': 720000,
                    'impact_score': Decimal('0.87')
                }
            ]
        }
        
        result = get_clutch_moments_by_match('TEST_123')
        assert len(result) == 1
        assert result[0]['match_id'] == 'TEST_123'
    
    @patch('handler.clutch_table')
    def test_get_top_clutch_moments_by_player(self, mock_table):
        """Test retrieving top clutch moments by player_id."""
        mock_table.query.return_value = {
            'Items': [
                {
                    'player_id': 'player_123',
                    'impact_score': Decimal('0.95')
                },
                {
                    'player_id': 'player_123',
                    'impact_score': Decimal('0.87')
                }
            ]
        }
        
        result = get_top_clutch_moments_by_player('player_123', limit=5)
        assert len(result) == 2
        assert result[0]['player_id'] == 'player_123'


class TestHandler:
    """Test Lambda handler function."""
    
    @patch('handler.store_clutch_moment')
    def test_handler_success(self, mock_store):
        """Test successful handler execution."""
        mock_store.return_value = True
        
        event = {
            'match_id': 'TEST_123',
            'player_id': 'player_123',
            'player_name': 'TestPlayer',
            'enriched_clutch_moments': [
                {
                    'start_timestamp': 720000,
                    'champion': 'Yasuo',
                    'impact_score': 0.87,
                    'narrative': 'Test narrative',
                    'features': {}
                }
            ]
        }
        
        result = handler(event, None)
        
        assert result['statusCode'] == 200
        assert result['stored_count'] == 1
        assert result['failed_count'] == 0
    
    @patch('handler.store_clutch_moment')
    def test_handler_with_experiment_metadata(self, mock_store):
        """Test handler with A/B testing experiment metadata."""
        mock_store.return_value = True
        
        event = {
            'match_id': 'TEST_123',
            'player_id': 'player_123',
            'player_name': 'TestPlayer',
            'enriched_clutch_moments': [
                {
                    'start_timestamp': 720000,
                    'champion': 'Yasuo',
                    'impact_score': 0.87,
                    'narrative': 'Test narrative',
                    'features': {},
                    'experiment_id': 'haiku-vs-sonnet-2025-01',
                    'variant_id': 'variant_a',
                    'model_id': 'anthropic.claude-3-haiku-20240307-v1:0',
                    'input_tokens': 150,
                    'output_tokens': 75,
                    'latency_ms': 450,
                    'cost_usd': 0.00015
                }
            ]
        }
        
        result = handler(event, None)
        
        assert result['statusCode'] == 200
        assert result['stored_count'] == 1
        
        # Verify experiment metadata was passed to store function
        call_args = mock_store.call_args[0][0]
        assert call_args['experiment_id'] == 'haiku-vs-sonnet-2025-01'
        assert call_args['variant_id'] == 'variant_a'
    
    def test_handler_missing_required_field(self):
        """Test handler with missing required field."""
        event = {
            'match_id': 'TEST_123',
            # Missing player_id and player_name
            'enriched_clutch_moments': []
        }
        
        result = handler(event, None)
        
        assert result['statusCode'] == 400
        assert 'error' in result
    
    @patch('handler.store_clutch_moment')
    def test_handler_partial_failure(self, mock_store):
        """Test handler with some items failing to store."""
        # First item succeeds, second fails
        mock_store.side_effect = [True, False]
        
        event = {
            'match_id': 'TEST_123',
            'player_id': 'player_123',
            'player_name': 'TestPlayer',
            'enriched_clutch_moments': [
                {
                    'start_timestamp': 720000,
                    'champion': 'Yasuo',
                    'impact_score': 0.87,
                    'narrative': 'Test narrative 1',
                    'features': {}
                },
                {
                    'start_timestamp': 750000,
                    'champion': 'Zed',
                    'impact_score': 0.92,
                    'narrative': 'Test narrative 2',
                    'features': {}
                }
            ]
        }
        
        result = handler(event, None)
        
        assert result['statusCode'] == 200
        assert result['stored_count'] == 1
        assert result['failed_count'] == 1
        assert 'errors' in result


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
