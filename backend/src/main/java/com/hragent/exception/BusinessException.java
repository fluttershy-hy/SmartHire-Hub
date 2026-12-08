package com.hragent.exception;

/**
 * Thrown when a request violates a business rule that should be shown to the client.
 */
public class BusinessException extends RuntimeException {

    public BusinessException(String message) {
        super(message);
    }
}
