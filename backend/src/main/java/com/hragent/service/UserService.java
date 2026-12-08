package com.hragent.service;

import com.hragent.dto.LoginDTO;
import com.hragent.dto.RegisterDTO;
import com.hragent.entity.SysUser;

import java.util.Map;

public interface UserService {

    Map<String, Object> login(LoginDTO loginDTO);

    SysUser register(RegisterDTO registerDTO);

    SysUser getUserById(Long id);
}