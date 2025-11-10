"""
Common Error Handling Module

Provides structured error responses and error codes for all Lambda functions.
Implements consistent error logging to CloudWatch with structured format.
"""

import logging
from typing import Dict, Optional
from datetime import datetime
from enum import Enum

logger = logging.getLogger()


class ErrorCode(Enum):
    """
    Standard error codes for clutch play detection pipeline.
    
    Error codes indicate the type of failure and whether it's recoverable.
    """
    # Extract Windows errors
    TIMELINE_MISSING = "TIMELINE_MISSING"
    EXTRACTION_FAILED = "EXTRACTION_FAILED"
    S3_DOWNLOAD_FAILED = "S3_DOWNLOAD_FAILED"
    JSON_PARSE_FAILED = "JSON_PARSE_FAILED"
    
    # Predict Clutch errors
    MODEL_NOT_FOUND = "MODEL_NOT_FOUND"
    MODEL_LOAD_FAILED = "MODEL_LOAD_FAILED"
    PREDICTION_FAILED = "PREDICTION_FAILED"
    
    # Enrich Narratives errors
    BEDROCK_THROTTLED = "BEDROCK_THROTTLED"
    BEDROCK_FAILED = "BEDROCK_FAILED"
    ENRICHMENT_FAILED = "ENRICHMENT_FAILED"
    
    # Storage errors
    DYNAMODB_WRITE_FAILED = "DYNAMODB_WRITE_FAILED"
    STORAGE_FAILED = "STORAGE_FAILED"
    
    # Generic errors
    INVALID_INPUT = "INVALID_INPUT"
    UNKNOWN_ERROR = "UNKNOWN_ERROR"


# Map error codes to recoverability
RECOVERABLE_ERRORS = {
    ErrorCode.S3_DOWNLOAD_FAILED: True,
    ErrorCode.BEDROCK_THROTTLED: True,
    ErrorCode.DYNAMODB_WRITE_FAILED: True,
    ErrorCode.TIMELINE_MISSING: False,
    ErrorCode.MODEL_NOT_FOUND: False,
    ErrorCode.INVALID_INPUT: False,
    ErrorCode.JSON_PARSE_FAILED: False,
    ErrorCode.MODEL_LOAD_FAILED: False,
    ErrorCode.PREDICTION_FAILED: False,
    ErrorCode.BEDROCK_FAILED: False,
    ErrorCode.ENRICHMENT_FAILED: False,
    ErrorCode.STORAGE_FAILED: False,
    ErrorCode.EXTRACTION_FAILED: False,
    ErrorCode.UNKNOWN_ERROR: False,
}


def create_error_response(
    error_code: ErrorCode,
    error_message: str,
    match_id: Optional[str] = None,
    additional_context: Optional[Dict] = None
) -> Dict:
    """
    Create a structured error response.
    
    Generates a consistent error response format with:
    - error_code: Standard error code from ErrorCode enum
    - error_message: Human-readable error description
    - match_id: Match identifier (if available)
    - timestamp: ISO 8601 timestamp of error
    - recoverable: Boolean indicating if error is retryable
    - context: Additional error context (optional)
    
    Args:
        error_code: ErrorCode enum value
        error_message: Human-readable error description
        match_id: Match identifier (optional)
        additional_context: Additional error context dict (optional)
    
    Returns:
        Structured error response dictionary
    """
    error_response = {
        "error_code": error_code.value,
        "error_message": error_message,
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "recoverable": RECOVERABLE_ERRORS.get(error_code, False)
    }
    
    if match_id:
        error_response["match_id"] = match_id
    
    if additional_context:
        error_response["context"] = additional_context
    
    return error_response


def log_structured_error(
    error_code: ErrorCode,
    error_message: str,
    match_id: Optional[str] = None,
    additional_context: Optional[Dict] = None,
    exc_info: bool = False
):
    """
    Log error to CloudWatch with structured format.
    
    Logs errors in a structured JSON format that can be easily
    queried and analyzed in CloudWatch Logs Insights.
    
    Args:
        error_code: ErrorCode enum value
        error_message: Human-readable error description
        match_id: Match identifier (optional)
        additional_context: Additional error context dict (optional)
        exc_info: Include exception traceback (default: False)
    """
    error_data = {
        "error_code": error_code.value,
        "error_message": error_message,
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "recoverable": RECOVERABLE_ERRORS.get(error_code, False)
    }
    
    if match_id:
        error_data["match_id"] = match_id
    
    if additional_context:
        error_data["context"] = additional_context
    
    # Log as structured JSON
    logger.error(
        f"Structured error: {error_data}",
        exc_info=exc_info,
        extra={"structured_error": error_data}
    )


def handle_exception(
    exception: Exception,
    match_id: Optional[str] = None,
    default_error_code: ErrorCode = ErrorCode.UNKNOWN_ERROR,
    additional_context: Optional[Dict] = None
) -> Dict:
    """
    Handle an exception and return structured error response.
    
    Maps common exceptions to appropriate error codes and creates
    structured error responses with logging.
    
    Args:
        exception: The exception to handle
        match_id: Match identifier (optional)
        default_error_code: Default error code if no specific mapping (default: UNKNOWN_ERROR)
        additional_context: Additional error context dict (optional)
    
    Returns:
        Structured error response dictionary
    """
    # Map exception types to error codes
    error_code = default_error_code
    error_message = str(exception)
    
    # Check for specific exception types
    exception_type = type(exception).__name__
    
    if "ClientError" in exception_type:
        # AWS SDK errors
        if hasattr(exception, 'response'):
            aws_error_code = exception.response.get('Error', {}).get('Code', '')
            
            if aws_error_code == 'NoSuchKey':
                error_code = ErrorCode.S3_DOWNLOAD_FAILED
                error_message = f"S3 object not found: {error_message}"
            elif aws_error_code in ['ThrottlingException', 'TooManyRequestsException']:
                error_code = ErrorCode.BEDROCK_THROTTLED
                error_message = f"Bedrock API throttled: {error_message}"
            elif 'DynamoDB' in str(exception):
                error_code = ErrorCode.DYNAMODB_WRITE_FAILED
                error_message = f"DynamoDB operation failed: {error_message}"
    
    elif "JSONDecodeError" in exception_type:
        error_code = ErrorCode.JSON_PARSE_FAILED
        error_message = f"Failed to parse JSON: {error_message}"
    
    elif "ValueError" in exception_type:
        error_code = ErrorCode.INVALID_INPUT
        error_message = f"Invalid input: {error_message}"
    
    elif "FileNotFoundError" in exception_type:
        error_code = ErrorCode.MODEL_NOT_FOUND
        error_message = f"Model file not found: {error_message}"
    
    # Log structured error
    log_structured_error(
        error_code=error_code,
        error_message=error_message,
        match_id=match_id,
        additional_context=additional_context,
        exc_info=True
    )
    
    # Create and return error response
    return create_error_response(
        error_code=error_code,
        error_message=error_message,
        match_id=match_id,
        additional_context=additional_context
    )
