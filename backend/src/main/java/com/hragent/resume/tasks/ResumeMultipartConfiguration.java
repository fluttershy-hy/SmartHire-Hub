package com.hragent.resume.tasks;

import jakarta.servlet.MultipartConfigElement;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.web.servlet.MultipartConfigFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.util.unit.DataSize;

@Configuration
public class ResumeMultipartConfiguration {
    @Bean
    public MultipartConfigElement multipartConfigElement(
            @Value("${spring.servlet.multipart.max-file-size:25MB}") DataSize fileSize,
            @Value("${spring.servlet.multipart.max-request-size:27MB}") DataSize requestSize) {
        MultipartConfigFactory factory = new MultipartConfigFactory();
        factory.setMaxFileSize(fileSize);
        factory.setMaxRequestSize(requestSize);
        return factory.createMultipartConfig();
    }
}
