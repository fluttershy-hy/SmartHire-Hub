package com.hragent.dto;

public class PolicyQueryRequestDTO {
    private String question;

    public PolicyQueryRequestDTO() {
    }

    public PolicyQueryRequestDTO(String question) {
        this.question = question;
    }

    public String getQuestion() {
        return question;
    }

    public void setQuestion(String question) {
        this.question = question;
    }
}
