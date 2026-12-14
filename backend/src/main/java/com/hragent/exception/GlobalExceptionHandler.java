package com.hragent.exception;

import com.hragent.common.Result;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class GlobalExceptionHandler {
    @ExceptionHandler(com.hragent.cache.RecruitmentReadCache.BusyException.class)
    public org.springframework.http.ResponseEntity<Result<String>> cacheBusy(com.hragent.cache.RecruitmentReadCache.BusyException error) {
        return org.springframework.http.ResponseEntity.status(503).header("Retry-After","1")
                .body(Result.fail(503,error.getMessage()));
    }

    @ExceptionHandler(SecurityException.class)
    public org.springframework.http.ResponseEntity<Result<String>> forbidden(SecurityException error) {
        return org.springframework.http.ResponseEntity.status(403).body(Result.fail(403, error.getMessage()));
    }

    @ExceptionHandler(RuntimeException.class)
    public Result<String> handleRuntimeException(RuntimeException e) {
        String message = e.getMessage();
        if (message == null || message.isBlank()) {
            Throwable cause = e.getCause();
            message = cause == null || cause.getMessage() == null || cause.getMessage().isBlank()
                    ? "请求处理失败，请检查后端日志。"
                    : cause.getMessage();
        }
        return Result.fail(400, message);
    }

    @ExceptionHandler(Exception.class)
    public Result<String> handleException(Exception e) {
        return Result.fail(500, "服务器异常：" + e.getMessage());
    }
}
