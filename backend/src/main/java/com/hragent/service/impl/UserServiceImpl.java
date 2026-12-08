package com.hragent.service.impl;

import com.baomidou.mybatisplus.core.conditions.query.QueryWrapper;
import com.hragent.auth.JwtTokenService;
import com.hragent.dto.LoginDTO;
import com.hragent.dto.RegisterDTO;
import com.hragent.entity.SysUser;
import com.hragent.mapper.SysUserMapper;
import com.hragent.service.UserService;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.stereotype.Service;

import java.util.HashMap;
import java.util.Map;

@Service
public class UserServiceImpl implements UserService {

    private final SysUserMapper sysUserMapper;
    private final JwtTokenService jwtTokenService;
    private final BCryptPasswordEncoder passwordEncoder = new BCryptPasswordEncoder();

    public UserServiceImpl(SysUserMapper sysUserMapper, JwtTokenService jwtTokenService) {
        this.sysUserMapper = sysUserMapper;
        this.jwtTokenService = jwtTokenService;
    }

    @Override
    public Map<String, Object> login(LoginDTO loginDTO) {
        if (loginDTO == null || loginDTO.getUsername() == null || loginDTO.getUsername().trim().isEmpty()) {
            throw new IllegalArgumentException("Username is required");
        }
        if (loginDTO.getPassword() == null || loginDTO.getPassword().trim().isEmpty()) {
            throw new IllegalArgumentException("Password is required");
        }

        SysUser user = sysUserMapper.selectOne(new QueryWrapper<SysUser>()
                .eq("username", loginDTO.getUsername().trim()));
        if (user == null || !passwordMatches(loginDTO.getPassword(), user.getPassword())) {
            throw new IllegalArgumentException("Invalid username or password");
        }

        // One-time migration for an already imported legacy demo database.
        if (!isBcryptHash(user.getPassword())) {
            user.setPassword(passwordEncoder.encode(loginDTO.getPassword()));
            sysUserMapper.updateById(user);
        }

        Map<String, Object> result = new HashMap<>();
        result.put("token", jwtTokenService.issue(user));
        result.put("tokenType", "Bearer");
        result.put("userId", user.getId());
        result.put("username", user.getUsername());
        result.put("name", user.getName());
        result.put("role", user.getRole());
        result.put("department", user.getDepartment());
        return result;
    }

    @Override
    public SysUser register(RegisterDTO registerDTO) {
        if (registerDTO == null || isBlank(registerDTO.getUsername()) || isBlank(registerDTO.getPassword())
                || isBlank(registerDTO.getName())) {
            throw new IllegalArgumentException("Username, password and name are required");
        }
        if (registerDTO.getPassword().length() < 6) {
            throw new IllegalArgumentException("Password must contain at least 6 characters");
        }
        if (sysUserMapper.selectOne(new QueryWrapper<SysUser>().eq("username", registerDTO.getUsername().trim())) != null) {
            throw new IllegalArgumentException("Username already exists");
        }

        SysUser user = new SysUser();
        user.setUsername(registerDTO.getUsername().trim());
        user.setPassword(passwordEncoder.encode(registerDTO.getPassword()));
        user.setName(registerDTO.getName().trim());
        user.setDepartment(registerDTO.getDepartment());
        user.setRole("employee");
        sysUserMapper.insert(user);
        return user;
    }

    @Override
    public SysUser getUserById(Long id) {
        SysUser user = sysUserMapper.selectById(id);
        if (user == null) throw new IllegalArgumentException("User was not found");
        return user;
    }

    private boolean passwordMatches(String rawPassword, String storedPassword) {
        if (storedPassword == null || storedPassword.isBlank()) return false;
        return isBcryptHash(storedPassword)
                ? passwordEncoder.matches(rawPassword, storedPassword)
                : rawPassword.equals(storedPassword);
    }

    private boolean isBcryptHash(String value) {
        return value.startsWith("$2a$") || value.startsWith("$2b$") || value.startsWith("$2y$");
    }

    private boolean isBlank(String value) {
        return value == null || value.trim().isEmpty();
    }
}
