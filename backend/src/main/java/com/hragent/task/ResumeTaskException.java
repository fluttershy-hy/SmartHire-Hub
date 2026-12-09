package com.hragent.task;

import org.springframework.http.HttpStatus;

public class ResumeTaskException extends RuntimeException {
    private final HttpStatus status;
    public ResumeTaskException(HttpStatus status, String message) {
        super(message);
        this.status = status;
    }
    public HttpStatus status() { return status; }
}
