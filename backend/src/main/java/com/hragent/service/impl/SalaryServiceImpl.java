package com.hragent.service.impl;

import com.baomidou.mybatisplus.core.conditions.query.QueryWrapper;
import com.hragent.entity.SalaryRecord;
import com.hragent.entity.SysUser;
import com.hragent.mapper.SalaryRecordMapper;
import com.hragent.mapper.SysUserMapper;
import com.hragent.service.SalaryService;
import org.springframework.stereotype.Service;

import java.util.List;

@Service
public class SalaryServiceImpl implements SalaryService {

    private final SalaryRecordMapper salaryRecordMapper;
    private final SysUserMapper sysUserMapper;

    public SalaryServiceImpl(SalaryRecordMapper salaryRecordMapper,
                             SysUserMapper sysUserMapper) {
        this.salaryRecordMapper = salaryRecordMapper;
        this.sysUserMapper = sysUserMapper;
    }

    @Override
    public List<SalaryRecord> querySalary(Long operatorId, Long targetUserId) {
        if (operatorId == null) {
            throw new RuntimeException("操作人ID不能为空");
        }

        if (targetUserId == null) {
            throw new RuntimeException("被查询用户ID不能为空");
        }

        boolean allowed = hasSalaryPermission(operatorId, targetUserId);

        if (!allowed) {
            throw new RuntimeException("权限不足，不能查询该员工薪资");
        }

        QueryWrapper<SalaryRecord> queryWrapper = new QueryWrapper<>();
        queryWrapper.eq("user_id", targetUserId);
        queryWrapper.orderByDesc("salary_month");

        return salaryRecordMapper.selectList(queryWrapper);
    }

    /**
     * ⚠️ 学校禁飞区 ③：薪资查询权限校验
     *
     * 这里你需要自己补核心判断逻辑。
     *
     * 判断思路：
     * 1. 查询操作人 operator
     * 2. 查询被查询人 targetUser
     * 3. 如果任意一个不存在，抛异常
     * 4. 如果 operatorId 等于 targetUserId，允许
     * 5. 如果 operator.role 是 admin，允许
     * 6. 如果 operator.role 是 hr，允许
     * 7. 如果 operator.role 是 manager，并且 targetUser.managerId 等于 operatorId，允许
     * 8. 其他情况拒绝
     */
    @Override
    public boolean hasSalaryPermission(Long operatorId, Long targetUserId) {
        SysUser operator = sysUserMapper.selectById(operatorId);
        SysUser targetUser = sysUserMapper.selectById(targetUserId);

        if (operator == null) {
            throw new RuntimeException("操作人不存在");
        }

        if (targetUser == null) {
            throw new RuntimeException("被查询用户不存在");
        }

        String role = operator.getRole();

        
if(operatorId.equals(targetUserId)){
    return true;
}
        

if("admin".equals(role)){
    return true;
}
        

if("hr".equals(role))
{
    return true;
}
     
if("manager".equals(role)&& targetUser.getManagerId() !=null && targetUser.getManagerId().equals(operatorId) )
{
return true;
}

        
        return false;
    }
}