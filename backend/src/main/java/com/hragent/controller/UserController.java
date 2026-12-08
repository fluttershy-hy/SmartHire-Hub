package com.hragent.controller;

import com.hragent.common.Result;
import com.hragent.auth.CurrentUser;
import com.hragent.dto.LoginDTO;
import com.hragent.dto.RegisterDTO;
import com.hragent.entity.SysUser;
import com.hragent.service.UserService;
import org.springframework.web.bind.annotation.*;
import jakarta.servlet.http.HttpServletRequest;

import java.util.Map;

@RestController
@RequestMapping("/api/user")
public class UserController {

    private final UserService userService;

    public UserController(UserService userService) {
        this.userService = userService;
    }

    @PostMapping("/login")
    public Result<Map<String, Object>> login(@RequestBody LoginDTO loginDTO) {
        Map<String, Object> data = userService.login(loginDTO);
        return Result.success(data);
    }

    @PostMapping("/register")
    public Result<SysUser> register(@RequestBody RegisterDTO registerDTO) {
        SysUser user = userService.register(registerDTO);
        return Result.success(user);
    }

    @GetMapping("/{id}")
    public Result<SysUser> getUserById(@PathVariable Long id, HttpServletRequest request) {
        CurrentUser.requireSelfOrPrivileged(request, id);
        SysUser user = userService.getUserById(id);
        return Result.success(user);
    }
}
