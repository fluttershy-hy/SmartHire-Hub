
package com.hragent.tools;

import java.util.Set;
import java.util.Map;

public record ToolDefinition(String name, Map<String,Object> parameterSchema,
        Set<String> requiredPermissions, String sideEffectType, boolean requiresApproval,
        int timeoutSeconds, int maxAttempts) {
}
