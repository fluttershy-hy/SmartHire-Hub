package com.hragent.exception;

import com.hragent.common.Result;
import com.hragent.task.ResumeTaskException;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.MissingRequestHeaderException;
import org.springframework.web.bind.MissingServletRequestParameterException;
import org.springframework.web.multipart.support.MissingServletRequestPartException;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class GlobalExceptionHandler {

    @ExceptionHandler({MissingRequestHeaderException.class, MissingServletRequestParameterException.class,
            MissingServletRequestPartException.class, MethodArgumentTypeMismatchException.class})
    public ResponseEntity<Result<String>> handleInvalidParameter(Exception e) {
        return ResponseEntity.badRequest().body(Result.fail(400, "请求参数缺失或格式有误。"));
    }

    @ExceptionHandler(ResumeTaskException.class)
    public ResponseEntity<Result<String>> handleTaskException(ResumeTaskException e) {
        return ResponseEntity.status(e.status()).body(Result.fail(e.status().value(), e.getMessage()));
    }

    @ExceptionHandler(SecurityException.class)
    public ResponseEntity<Result<String>> handleSecurityException(SecurityException e) {
        return ResponseEntity.status(403).body(Result.fail(403, e.getMessage()));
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
