# Kubernetes MCP Server Enhancements

## Summary

Enhanced the Kubernetes MCP server from **8 tools** to **23 tools**, nearly tripling the capabilities for comprehensive cluster observability.

## Enhancement Date
January 29, 2026

## Tool Count Evolution
- **Before**: 8 tools
- **After**: 23 tools
- **Growth**: +15 tools (187.5% increase)

## New Tools Added (15)

### Pod Troubleshooting (2 tools)
1. **`get_pod_detailed`** - Get comprehensive pod information including:
   - Container states (running/waiting/terminated)
   - Pod conditions with reasons and messages
   - QoS class
   - Detailed container restart information

2. **`get_pod_previous_logs`** - Critical for crash investigation:
   - Retrieve logs from previous pod instances
   - Essential for debugging pods that have restarted
   - Supports container selection and tail lines

### Configuration Management (3 tools)
3. **`get_configmaps`** - List ConfigMaps in namespace(s)
4. **`get_configmap`** - Get specific ConfigMap with full data
5. **`get_secrets`** - List secrets metadata (security-conscious):
   - Only exposes name, namespace, type, and keys
   - Never returns actual secret values
   - Safe for AI agents to use

### Storage Resources (2 tools)
6. **`get_persistent_volumes`** - List all PVs with:
   - Capacity and access modes
   - Claim bindings
   - Storage class information

7. **`get_persistent_volume_claims`** - List PVCs with status and capacity

### Advanced Workloads (3 tools)
8. **`get_statefulsets`** - Monitor StatefulSet status
9. **`get_daemonsets`** - Track DaemonSet deployments
10. **`get_jobs`** - View batch job status and completion
11. **`get_cronjobs`** - Monitor scheduled jobs with:
    - Schedule information
    - Last execution times
    - Active job count

### Networking (1 tool)
12. **`get_ingresses`** - View ingress rules with:
    - Host and path routing
    - Backend service mappings
    - TLS configuration

### Resource Governance (2 tools)
13. **`get_resource_quotas`** - Monitor namespace quotas:
    - Hard limits
    - Current usage
    - Capacity planning data

14. **`get_limit_ranges`** - View resource limits:
    - Min/max resource constraints
    - Default values and requests
    - Container-level limits

### Autoscaling (1 tool)
15. **`get_horizontal_pod_autoscalers`** - Monitor HPAs:
    - Target metrics (CPU percentage)
    - Current vs desired replicas
    - Min/max replica bounds

## Technical Improvements

### New API Client Integrations
Added support for additional Kubernetes API groups:
- `NetworkingV1Api` - For Ingress resources
- `BatchV1Api` - For Jobs and CronJobs
- `AutoscalingV1Api` - For Horizontal Pod Autoscalers

### Enhanced Formatters
Created 15 new formatter functions for structured data:
- `format_configmap()` - ConfigMap formatting
- `format_secret()` - Secure secret metadata formatting
- `format_pv()` - PersistentVolume formatting
- `format_pvc()` - PersistentVolumeClaim formatting
- `format_ingress()` - Ingress with routing rules
- `format_statefulset()` - StatefulSet status
- `format_daemonset()` - DaemonSet deployment status
- `format_job()` - Job completion tracking
- `format_cronjob()` - CronJob scheduling info
- `format_resource_quota()` - Quota usage
- `format_limit_range()` - Resource limits
- `format_hpa()` - Autoscaler status
- `format_pod_detailed()` - Comprehensive pod details with conditions

### Error Handling
- Added graceful handling for `get_pod_previous_logs` when logs unavailable
- Improved error messages for missing resources
- Better exception handling for API errors

## Use Cases Enabled

### 1. Crash Investigation
```
Use get_pod_previous_logs to retrieve logs from crashed pods
Use get_pod_detailed to understand failure conditions
Use get_events to see recent cluster events related to the crash
```

### 2. Capacity Planning
```
Use get_resource_quotas to check namespace limits
Use get_limit_ranges to understand resource constraints
Use get_horizontal_pod_autoscalers to see scaling behavior
```

### 3. Storage Troubleshooting
```
Use get_persistent_volumes to check PV availability
Use get_persistent_volume_claims to verify PVC bindings
Use get_statefulsets to monitor stateful application storage
```

### 4. Configuration Management
```
Use get_configmaps to audit configuration
Use get_secrets to inventory secret usage (safely)
Use get_ingresses to understand routing configuration
```

### 5. Workload Monitoring
```
Use get_statefulsets for stateful applications
Use get_daemonsets for node-level services
Use get_jobs and get_cronjobs for batch processing
```

## Security Considerations

### Read-Only Design
All 23 tools remain **strictly read-only**:
- No create, update, or delete operations
- No ability to modify cluster state
- Safe for AI agents to explore freely

### Secret Protection
The `get_secrets` tool follows security best practices:
- **Never** exposes secret values
- Only shows metadata (name, type, keys)
- Suitable for inventory and audit purposes
- Prevents accidental secret leakage

### RBAC Requirements
Updated ClusterRole now requires:
```yaml
- apiGroups: ["", "apps", "batch", "networking.k8s.io", "autoscaling"]
  resources: [pods, deployments, statefulsets, jobs, ingresses, ...]
  verbs: ["get", "list"]
```

## Documentation

### Created Files
1. **README.md** (new) - Comprehensive documentation:
   - All 23 tools documented with examples
   - Deployment guides (Docker + Kubernetes)
   - RBAC configuration
   - Security considerations
   - Troubleshooting guide

2. **ENHANCEMENTS.md** (this file) - Enhancement tracking

### Updated Files
1. **server.py** - Enhanced from 336 to 800+ lines
2. **requirements.txt** - Already had all needed dependencies
3. **Dockerfile** - No changes needed

## Testing Recommendations

### Unit Tests
- Test each formatter function with sample K8s objects
- Verify error handling for missing resources
- Test namespace filtering (specific vs "all")

### Integration Tests
- Deploy to test cluster with limited RBAC
- Verify all 23 tools return valid data
- Test previous logs with crashed pods
- Verify secret tool doesn't leak values

### Performance Tests
- List operations across many namespaces
- Large result set handling
- Concurrent tool calls

## Future Enhancement Opportunities

### Additional Tools (Not Yet Implemented)
1. **Metrics Integration** - If metrics-server available:
   - `get_pod_metrics` - Real-time CPU/memory usage
   - `get_node_metrics` - Node resource consumption

2. **Advanced Analysis**:
   - `analyze_pod_crashes` - AI-powered crash analysis
   - `check_pod_readiness` - Readiness probe diagnostics
   - `get_resource_recommendations` - Right-sizing suggestions

3. **Network Policies**:
   - `get_network_policies` - Network isolation rules
   - `get_endpoints` - Service endpoint details

4. **Custom Resources**:
   - Generic CRD viewer for extensibility
   - Support for Istio, Argo, etc.

5. **Exec Capabilities** (carefully):
   - Read-only commands in pods (ls, ps, netstat)
   - Diagnostic information gathering

## Comparison with Original

### Original (8 tools)
- Basic pod operations
- Simple deployment listing
- Node and namespace info
- Basic events
- Limited troubleshooting

### Enhanced (23 tools)
- ✅ Comprehensive pod troubleshooting
- ✅ Full workload coverage
- ✅ Storage management visibility
- ✅ Configuration management
- ✅ Resource governance tracking
- ✅ Autoscaling monitoring
- ✅ Networking configuration
- ✅ Batch job management

## Impact on Observability Agent System

### Enhanced Kubernetes Agent Capabilities
The Kubernetes agent can now:
1. **Deep troubleshooting** - Investigate crashes with previous logs
2. **Capacity planning** - Analyze quotas and limits
3. **Storage operations** - Monitor PV/PVC lifecycle
4. **Configuration audit** - Review ConfigMaps and Secrets inventory
5. **Comprehensive monitoring** - Cover all major workload types
6. **Autoscaling insights** - Track HPA behavior

### Better User Queries Supported
Users can now ask:
- "Why did my pod crash?" (previous logs + conditions)
- "Are we hitting resource limits?" (quotas + limits)
- "What storage is being used?" (PVs + PVCs)
- "Show me all scheduled jobs" (CronJobs)
- "What's the ingress configuration?" (Ingresses)
- "Is my app autoscaling properly?" (HPAs)

## Conclusion

This enhancement transforms the Kubernetes MCP server from a basic monitoring tool into a comprehensive cluster observability platform. The 187.5% increase in capabilities enables the observability agent system to provide significantly deeper insights and troubleshooting support for Kubernetes environments.

All enhancements maintain the read-only security model while maximizing the value delivered to AI agents and end users.
