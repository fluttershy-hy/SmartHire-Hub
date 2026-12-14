package com.hragent.controller;

import com.hragent.auth.CurrentUser;
import com.hragent.cache.RecruitmentReadCache;
import com.hragent.common.Result;
import com.hragent.mapper.SysUserMapper;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.web.bind.annotation.*;
import java.util.Map;

@RestController
@RequestMapping("/api/system/recruitment-cache")
public class RecruitmentCacheController {
    private final RecruitmentReadCache cache;
    private final SysUserMapper users;
    public RecruitmentCacheController(RecruitmentReadCache cache,SysUserMapper users) { this.cache=cache;this.users=users; }

    @GetMapping
    public Result<Map<String,Object>> metrics(HttpServletRequest request) {
        var user=users.selectById(CurrentUser.require(request).id());
        if(user==null || !"admin".equals(user.getRole())) throw new SecurityException("仅管理员可查看缓存运行指标");
        return Result.success(cache.metrics());
    }
}
