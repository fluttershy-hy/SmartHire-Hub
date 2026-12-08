package com.hragent.dto;

import lombok.Data;

@Data
public class RegisterDTO {

    private String username;

    private String password;

    private String name;

    private String department;
}