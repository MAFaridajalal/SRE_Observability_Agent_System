"""
Enhanced Kubernetes MCP Server for Observability Agent System.

A comprehensive MCP server that provides extensive Kubernetes cluster visibility.
Properly handles both in-cluster and local kubeconfig configuration.
Exposes 23 read-only Kubernetes operations via SSE transport.

Capabilities:
- Pod management: list, details, logs, previous logs, conditions
- Workloads: Deployments, StatefulSets, DaemonSets, Jobs, CronJobs
- Networking: Services, Ingresses
- Storage: PersistentVolumes, PersistentVolumeClaims
- Configuration: ConfigMaps, Secrets (metadata only)
- Resources: ResourceQuotas, LimitRanges
- Scaling: HorizontalPodAutoscalers
- Monitoring: Nodes, Namespaces, Events
"""

import os
import json
import logging
from kubernetes import client, config
from kubernetes.client.rest import ApiException
from mcp.server import Server
from mcp.server.sse import SseServerTransport
from mcp.types import Tool, TextContent
from starlette.applications import Starlette
from starlette.routing import Route
from starlette.responses import JSONResponse
import uvicorn

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize Kubernetes client
def init_kubernetes():
    """Initialize Kubernetes client with in-cluster or kubeconfig."""
    try:
        # Try in-cluster config first
        config.load_incluster_config()
        logger.info("Loaded in-cluster Kubernetes configuration")
    except config.ConfigException:
        try:
            # Fall back to kubeconfig
            config.load_kube_config()
            logger.info("Loaded kubeconfig Kubernetes configuration")
        except config.ConfigException as e:
            logger.error(f"Failed to load Kubernetes configuration: {e}")
            raise

init_kubernetes()
core_v1 = client.CoreV1Api()
apps_v1 = client.AppsV1Api()
networking_v1 = client.NetworkingV1Api()
batch_v1 = client.BatchV1Api()
autoscaling_v1 = client.AutoscalingV1Api()

# Create MCP server
mcp_server = Server("kubernetes-mcp")


def format_pod(pod) -> dict:
    """Format pod info for response."""
    return {
        "name": pod.metadata.name,
        "namespace": pod.metadata.namespace,
        "status": pod.status.phase,
        "ready": all(c.ready for c in (pod.status.container_statuses or [])),
        "restarts": sum(c.restart_count for c in (pod.status.container_statuses or [])),
        "node": pod.spec.node_name,
        "created": pod.metadata.creation_timestamp.isoformat() if pod.metadata.creation_timestamp else None
    }


def format_deployment(dep) -> dict:
    """Format deployment info for response."""
    return {
        "name": dep.metadata.name,
        "namespace": dep.metadata.namespace,
        "replicas": dep.spec.replicas,
        "ready_replicas": dep.status.ready_replicas or 0,
        "available_replicas": dep.status.available_replicas or 0,
        "created": dep.metadata.creation_timestamp.isoformat() if dep.metadata.creation_timestamp else None
    }


def format_node(node) -> dict:
    """Format node info for response."""
    conditions = {c.type: c.status for c in (node.status.conditions or [])}
    return {
        "name": node.metadata.name,
        "status": "Ready" if conditions.get("Ready") == "True" else "NotReady",
        "roles": [l.split("/")[1] for l in node.metadata.labels if l.startswith("node-role.kubernetes.io/")],
        "version": node.status.node_info.kubelet_version if node.status.node_info else None,
        "os": node.status.node_info.os_image if node.status.node_info else None
    }


def format_service(svc) -> dict:
    """Format service info for response."""
    return {
        "name": svc.metadata.name,
        "namespace": svc.metadata.namespace,
        "type": svc.spec.type,
        "cluster_ip": svc.spec.cluster_ip,
        "ports": [{"port": p.port, "target_port": p.target_port, "protocol": p.protocol} for p in (svc.spec.ports or [])]
    }


def format_namespace(ns) -> dict:
    """Format namespace info for response."""
    return {
        "name": ns.metadata.name,
        "status": ns.status.phase,
        "created": ns.metadata.creation_timestamp.isoformat() if ns.metadata.creation_timestamp else None
    }


def format_event(event) -> dict:
    """Format event info for response."""
    return {
        "type": event.type,
        "reason": event.reason,
        "message": event.message,
        "object": f"{event.involved_object.kind}/{event.involved_object.name}",
        "namespace": event.metadata.namespace,
        "count": event.count,
        "last_seen": event.last_timestamp.isoformat() if event.last_timestamp else None
    }


def format_configmap(cm) -> dict:
    """Format configmap info for response."""
    return {
        "name": cm.metadata.name,
        "namespace": cm.metadata.namespace,
        "data_keys": list(cm.data.keys()) if cm.data else [],
        "created": cm.metadata.creation_timestamp.isoformat() if cm.metadata.creation_timestamp else None
    }


def format_secret(secret) -> dict:
    """Format secret metadata (no sensitive data)."""
    return {
        "name": secret.metadata.name,
        "namespace": secret.metadata.namespace,
        "type": secret.type,
        "data_keys": list(secret.data.keys()) if secret.data else [],
        "created": secret.metadata.creation_timestamp.isoformat() if secret.metadata.creation_timestamp else None
    }


def format_pv(pv) -> dict:
    """Format persistent volume info."""
    return {
        "name": pv.metadata.name,
        "capacity": pv.spec.capacity.get("storage") if pv.spec.capacity else None,
        "access_modes": pv.spec.access_modes or [],
        "status": pv.status.phase,
        "claim": f"{pv.spec.claim_ref.namespace}/{pv.spec.claim_ref.name}" if pv.spec.claim_ref else None,
        "storage_class": pv.spec.storage_class_name
    }


def format_pvc(pvc) -> dict:
    """Format persistent volume claim info."""
    return {
        "name": pvc.metadata.name,
        "namespace": pvc.metadata.namespace,
        "status": pvc.status.phase,
        "capacity": pvc.status.capacity.get("storage") if pvc.status.capacity else None,
        "access_modes": pvc.spec.access_modes or [],
        "storage_class": pvc.spec.storage_class_name,
        "volume_name": pvc.spec.volume_name
    }


def format_ingress(ing) -> dict:
    """Format ingress info."""
    rules = []
    if ing.spec.rules:
        for rule in ing.spec.rules:
            if rule.http and rule.http.paths:
                for path in rule.http.paths:
                    rules.append({
                        "host": rule.host or "*",
                        "path": path.path,
                        "service": path.backend.service.name if path.backend.service else None,
                        "port": path.backend.service.port.number if path.backend.service and path.backend.service.port else None
                    })
    return {
        "name": ing.metadata.name,
        "namespace": ing.metadata.namespace,
        "ingress_class": ing.spec.ingress_class_name,
        "rules": rules,
        "tls": [{"hosts": tls.hosts or []} for tls in (ing.spec.tls or [])]
    }


def format_statefulset(sts) -> dict:
    """Format statefulset info."""
    return {
        "name": sts.metadata.name,
        "namespace": sts.metadata.namespace,
        "replicas": sts.spec.replicas,
        "ready_replicas": sts.status.ready_replicas or 0,
        "current_replicas": sts.status.current_replicas or 0,
        "service_name": sts.spec.service_name,
        "created": sts.metadata.creation_timestamp.isoformat() if sts.metadata.creation_timestamp else None
    }


def format_daemonset(ds) -> dict:
    """Format daemonset info."""
    return {
        "name": ds.metadata.name,
        "namespace": ds.metadata.namespace,
        "desired": ds.status.desired_number_scheduled or 0,
        "current": ds.status.current_number_scheduled or 0,
        "ready": ds.status.number_ready or 0,
        "available": ds.status.number_available or 0,
        "created": ds.metadata.creation_timestamp.isoformat() if ds.metadata.creation_timestamp else None
    }


def format_job(job) -> dict:
    """Format job info."""
    return {
        "name": job.metadata.name,
        "namespace": job.metadata.namespace,
        "completions": job.spec.completions,
        "parallelism": job.spec.parallelism,
        "active": job.status.active or 0,
        "succeeded": job.status.succeeded or 0,
        "failed": job.status.failed or 0,
        "start_time": job.status.start_time.isoformat() if job.status.start_time else None,
        "completion_time": job.status.completion_time.isoformat() if job.status.completion_time else None
    }


def format_cronjob(cj) -> dict:
    """Format cronjob info."""
    return {
        "name": cj.metadata.name,
        "namespace": cj.metadata.namespace,
        "schedule": cj.spec.schedule,
        "suspend": cj.spec.suspend or False,
        "active": len(cj.status.active) if cj.status.active else 0,
        "last_schedule": cj.status.last_schedule_time.isoformat() if cj.status.last_schedule_time else None,
        "last_successful": cj.status.last_successful_time.isoformat() if cj.status.last_successful_time else None
    }


def format_resource_quota(rq) -> dict:
    """Format resource quota info."""
    return {
        "name": rq.metadata.name,
        "namespace": rq.metadata.namespace,
        "hard": dict(rq.status.hard) if rq.status.hard else {},
        "used": dict(rq.status.used) if rq.status.used else {}
    }


def format_limit_range(lr) -> dict:
    """Format limit range info."""
    limits = []
    if lr.spec.limits:
        for limit in lr.spec.limits:
            limits.append({
                "type": limit.type,
                "max": dict(limit.max) if limit.max else {},
                "min": dict(limit.min) if limit.min else {},
                "default": dict(limit.default) if limit.default else {},
                "default_request": dict(limit.default_request) if limit.default_request else {}
            })
    return {
        "name": lr.metadata.name,
        "namespace": lr.metadata.namespace,
        "limits": limits
    }


def format_hpa(hpa) -> dict:
    """Format horizontal pod autoscaler info."""
    return {
        "name": hpa.metadata.name,
        "namespace": hpa.metadata.namespace,
        "target": f"{hpa.spec.scale_target_ref.kind}/{hpa.spec.scale_target_ref.name}",
        "min_replicas": hpa.spec.min_replicas,
        "max_replicas": hpa.spec.max_replicas,
        "current_replicas": hpa.status.current_replicas or 0,
        "desired_replicas": hpa.status.desired_replicas or 0,
        "target_cpu_percentage": hpa.spec.target_cpu_utilization_percentage
    }


def format_pod_detailed(pod) -> dict:
    """Format detailed pod info including conditions and resource usage."""
    conditions = []
    if pod.status.conditions:
        for c in pod.status.conditions:
            conditions.append({
                "type": c.type,
                "status": c.status,
                "reason": c.reason,
                "message": c.message,
                "last_transition": c.last_transition_time.isoformat() if c.last_transition_time else None
            })

    containers = []
    if pod.status.container_statuses:
        for c in pod.status.container_statuses:
            state_info = {}
            if c.state:
                if c.state.running:
                    state_info = {"state": "running", "started_at": c.state.running.started_at.isoformat() if c.state.running.started_at else None}
                elif c.state.waiting:
                    state_info = {"state": "waiting", "reason": c.state.waiting.reason, "message": c.state.waiting.message}
                elif c.state.terminated:
                    state_info = {
                        "state": "terminated",
                        "reason": c.state.terminated.reason,
                        "exit_code": c.state.terminated.exit_code,
                        "started_at": c.state.terminated.started_at.isoformat() if c.state.terminated.started_at else None,
                        "finished_at": c.state.terminated.finished_at.isoformat() if c.state.terminated.finished_at else None
                    }

            containers.append({
                "name": c.name,
                "ready": c.ready,
                "restart_count": c.restart_count,
                "image": c.image,
                **state_info
            })

    return {
        "name": pod.metadata.name,
        "namespace": pod.metadata.namespace,
        "status": pod.status.phase,
        "node": pod.spec.node_name,
        "ip": pod.status.pod_ip,
        "conditions": conditions,
        "containers": containers,
        "qos_class": pod.status.qos_class,
        "created": pod.metadata.creation_timestamp.isoformat() if pod.metadata.creation_timestamp else None
    }


@mcp_server.list_tools()
async def list_tools() -> list[Tool]:
    """List available Kubernetes tools."""
    return [
        Tool(
            name="get_pods",
            description="List pods in a namespace or all namespaces",
            inputSchema={
                "type": "object",
                "properties": {
                    "namespace": {"type": "string", "description": "Namespace to list pods from. Use 'all' for all namespaces."}
                }
            }
        ),
        Tool(
            name="get_pod",
            description="Get details of a specific pod",
            inputSchema={
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "Pod name"},
                    "namespace": {"type": "string", "description": "Pod namespace", "default": "default"}
                },
                "required": ["name"]
            }
        ),
        Tool(
            name="get_pod_logs",
            description="Get logs from a pod",
            inputSchema={
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "Pod name"},
                    "namespace": {"type": "string", "description": "Pod namespace", "default": "default"},
                    "container": {"type": "string", "description": "Container name (optional)"},
                    "tail_lines": {"type": "integer", "description": "Number of lines to tail", "default": 100}
                },
                "required": ["name"]
            }
        ),
        Tool(
            name="get_deployments",
            description="List deployments in a namespace or all namespaces",
            inputSchema={
                "type": "object",
                "properties": {
                    "namespace": {"type": "string", "description": "Namespace. Use 'all' for all namespaces."}
                }
            }
        ),
        Tool(
            name="get_services",
            description="List services in a namespace or all namespaces",
            inputSchema={
                "type": "object",
                "properties": {
                    "namespace": {"type": "string", "description": "Namespace. Use 'all' for all namespaces."}
                }
            }
        ),
        Tool(
            name="get_nodes",
            description="List all cluster nodes",
            inputSchema={"type": "object", "properties": {}}
        ),
        Tool(
            name="get_namespaces",
            description="List all namespaces",
            inputSchema={"type": "object", "properties": {}}
        ),
        Tool(
            name="get_events",
            description="Get recent events in a namespace",
            inputSchema={
                "type": "object",
                "properties": {
                    "namespace": {"type": "string", "description": "Namespace. Use 'all' for all namespaces."},
                    "limit": {"type": "integer", "description": "Max events to return", "default": 20}
                }
            }
        ),
        Tool(
            name="get_pod_detailed",
            description="Get detailed information about a pod including conditions and container states",
            inputSchema={
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "Pod name"},
                    "namespace": {"type": "string", "description": "Pod namespace", "default": "default"}
                },
                "required": ["name"]
            }
        ),
        Tool(
            name="get_pod_previous_logs",
            description="Get logs from the previous instance of a pod (useful for crash investigation)",
            inputSchema={
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "Pod name"},
                    "namespace": {"type": "string", "description": "Pod namespace", "default": "default"},
                    "container": {"type": "string", "description": "Container name (optional)"},
                    "tail_lines": {"type": "integer", "description": "Number of lines to tail", "default": 100}
                },
                "required": ["name"]
            }
        ),
        Tool(
            name="get_configmaps",
            description="List ConfigMaps in a namespace",
            inputSchema={
                "type": "object",
                "properties": {
                    "namespace": {"type": "string", "description": "Namespace. Use 'all' for all namespaces."}
                }
            }
        ),
        Tool(
            name="get_configmap",
            description="Get a specific ConfigMap with its data",
            inputSchema={
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "ConfigMap name"},
                    "namespace": {"type": "string", "description": "Namespace", "default": "default"}
                },
                "required": ["name"]
            }
        ),
        Tool(
            name="get_secrets",
            description="List Secrets metadata in a namespace (no sensitive data exposed)",
            inputSchema={
                "type": "object",
                "properties": {
                    "namespace": {"type": "string", "description": "Namespace. Use 'all' for all namespaces."}
                }
            }
        ),
        Tool(
            name="get_persistent_volumes",
            description="List all Persistent Volumes in the cluster",
            inputSchema={"type": "object", "properties": {}}
        ),
        Tool(
            name="get_persistent_volume_claims",
            description="List Persistent Volume Claims in a namespace",
            inputSchema={
                "type": "object",
                "properties": {
                    "namespace": {"type": "string", "description": "Namespace. Use 'all' for all namespaces."}
                }
            }
        ),
        Tool(
            name="get_ingresses",
            description="List Ingresses in a namespace",
            inputSchema={
                "type": "object",
                "properties": {
                    "namespace": {"type": "string", "description": "Namespace. Use 'all' for all namespaces."}
                }
            }
        ),
        Tool(
            name="get_statefulsets",
            description="List StatefulSets in a namespace",
            inputSchema={
                "type": "object",
                "properties": {
                    "namespace": {"type": "string", "description": "Namespace. Use 'all' for all namespaces."}
                }
            }
        ),
        Tool(
            name="get_daemonsets",
            description="List DaemonSets in a namespace",
            inputSchema={
                "type": "object",
                "properties": {
                    "namespace": {"type": "string", "description": "Namespace. Use 'all' for all namespaces."}
                }
            }
        ),
        Tool(
            name="get_jobs",
            description="List Jobs in a namespace",
            inputSchema={
                "type": "object",
                "properties": {
                    "namespace": {"type": "string", "description": "Namespace. Use 'all' for all namespaces."}
                }
            }
        ),
        Tool(
            name="get_cronjobs",
            description="List CronJobs in a namespace",
            inputSchema={
                "type": "object",
                "properties": {
                    "namespace": {"type": "string", "description": "Namespace. Use 'all' for all namespaces."}
                }
            }
        ),
        Tool(
            name="get_resource_quotas",
            description="List Resource Quotas in a namespace",
            inputSchema={
                "type": "object",
                "properties": {
                    "namespace": {"type": "string", "description": "Namespace. Use 'all' for all namespaces."}
                }
            }
        ),
        Tool(
            name="get_limit_ranges",
            description="List Limit Ranges in a namespace",
            inputSchema={
                "type": "object",
                "properties": {
                    "namespace": {"type": "string", "description": "Namespace. Use 'all' for all namespaces."}
                }
            }
        ),
        Tool(
            name="get_horizontal_pod_autoscalers",
            description="List Horizontal Pod Autoscalers in a namespace",
            inputSchema={
                "type": "object",
                "properties": {
                    "namespace": {"type": "string", "description": "Namespace. Use 'all' for all namespaces."}
                }
            }
        )
    ]


@mcp_server.call_tool()
async def call_tool(name: str, arguments: dict) -> list[TextContent]:
    """Execute a Kubernetes tool."""
    try:
        result = await execute_tool(name, arguments)
        return [TextContent(type="text", text=json.dumps(result, indent=2))]
    except ApiException as e:
        error = {"error": f"Kubernetes API error: {e.reason}", "status": e.status}
        return [TextContent(type="text", text=json.dumps(error))]
    except Exception as e:
        error = {"error": str(e)}
        return [TextContent(type="text", text=json.dumps(error))]


async def execute_tool(name: str, arguments: dict) -> dict:
    """Execute a specific tool and return results."""
    namespace = arguments.get("namespace", "default")
    all_namespaces = namespace == "all" or not namespace

    if name == "get_pods":
        if all_namespaces:
            pods = core_v1.list_pod_for_all_namespaces()
        else:
            pods = core_v1.list_namespaced_pod(namespace)
        return {"pods": [format_pod(p) for p in pods.items], "count": len(pods.items)}

    elif name == "get_pod":
        pod_name = arguments.get("name")
        ns = arguments.get("namespace", "default")
        pod = core_v1.read_namespaced_pod(pod_name, ns)
        return {"pod": format_pod(pod)}

    elif name == "get_pod_logs":
        pod_name = arguments.get("name")
        ns = arguments.get("namespace", "default")
        container = arguments.get("container")
        tail_lines = arguments.get("tail_lines", 100)

        kwargs = {"name": pod_name, "namespace": ns, "tail_lines": tail_lines}
        if container:
            kwargs["container"] = container

        logs = core_v1.read_namespaced_pod_log(**kwargs)
        return {"logs": logs, "pod": pod_name, "namespace": ns}

    elif name == "get_deployments":
        if all_namespaces:
            deps = apps_v1.list_deployment_for_all_namespaces()
        else:
            deps = apps_v1.list_namespaced_deployment(namespace)
        return {"deployments": [format_deployment(d) for d in deps.items], "count": len(deps.items)}

    elif name == "get_services":
        if all_namespaces:
            svcs = core_v1.list_service_for_all_namespaces()
        else:
            svcs = core_v1.list_namespaced_service(namespace)
        return {"services": [format_service(s) for s in svcs.items], "count": len(svcs.items)}

    elif name == "get_nodes":
        nodes = core_v1.list_node()
        return {"nodes": [format_node(n) for n in nodes.items], "count": len(nodes.items)}

    elif name == "get_namespaces":
        namespaces = core_v1.list_namespace()
        return {"namespaces": [format_namespace(n) for n in namespaces.items], "count": len(namespaces.items)}

    elif name == "get_events":
        limit = arguments.get("limit", 20)
        if all_namespaces:
            events = core_v1.list_event_for_all_namespaces(limit=limit)
        else:
            events = core_v1.list_namespaced_event(namespace, limit=limit)
        return {"events": [format_event(e) for e in events.items], "count": len(events.items)}

    elif name == "get_pod_detailed":
        pod_name = arguments.get("name")
        ns = arguments.get("namespace", "default")
        pod = core_v1.read_namespaced_pod(pod_name, ns)
        return {"pod": format_pod_detailed(pod)}

    elif name == "get_pod_previous_logs":
        pod_name = arguments.get("name")
        ns = arguments.get("namespace", "default")
        container = arguments.get("container")
        tail_lines = arguments.get("tail_lines", 100)

        kwargs = {"name": pod_name, "namespace": ns, "tail_lines": tail_lines, "previous": True}
        if container:
            kwargs["container"] = container

        try:
            logs = core_v1.read_namespaced_pod_log(**kwargs)
            return {"logs": logs, "pod": pod_name, "namespace": ns, "previous": True}
        except ApiException as e:
            if e.status == 400:
                return {"error": "Previous logs not available (pod may not have restarted)", "pod": pod_name}
            raise

    elif name == "get_configmaps":
        if all_namespaces:
            cms = core_v1.list_config_map_for_all_namespaces()
        else:
            cms = core_v1.list_namespaced_config_map(namespace)
        return {"configmaps": [format_configmap(cm) for cm in cms.items], "count": len(cms.items)}

    elif name == "get_configmap":
        cm_name = arguments.get("name")
        ns = arguments.get("namespace", "default")
        cm = core_v1.read_namespaced_config_map(cm_name, ns)
        result = format_configmap(cm)
        result["data"] = dict(cm.data) if cm.data else {}
        return {"configmap": result}

    elif name == "get_secrets":
        if all_namespaces:
            secrets = core_v1.list_secret_for_all_namespaces()
        else:
            secrets = core_v1.list_namespaced_secret(namespace)
        return {"secrets": [format_secret(s) for s in secrets.items], "count": len(secrets.items)}

    elif name == "get_persistent_volumes":
        pvs = core_v1.list_persistent_volume()
        return {"persistent_volumes": [format_pv(pv) for pv in pvs.items], "count": len(pvs.items)}

    elif name == "get_persistent_volume_claims":
        if all_namespaces:
            pvcs = core_v1.list_persistent_volume_claim_for_all_namespaces()
        else:
            pvcs = core_v1.list_namespaced_persistent_volume_claim(namespace)
        return {"persistent_volume_claims": [format_pvc(pvc) for pvc in pvcs.items], "count": len(pvcs.items)}

    elif name == "get_ingresses":
        if all_namespaces:
            ings = networking_v1.list_ingress_for_all_namespaces()
        else:
            ings = networking_v1.list_namespaced_ingress(namespace)
        return {"ingresses": [format_ingress(ing) for ing in ings.items], "count": len(ings.items)}

    elif name == "get_statefulsets":
        if all_namespaces:
            stss = apps_v1.list_stateful_set_for_all_namespaces()
        else:
            stss = apps_v1.list_namespaced_stateful_set(namespace)
        return {"statefulsets": [format_statefulset(sts) for sts in stss.items], "count": len(stss.items)}

    elif name == "get_daemonsets":
        if all_namespaces:
            dss = apps_v1.list_daemon_set_for_all_namespaces()
        else:
            dss = apps_v1.list_namespaced_daemon_set(namespace)
        return {"daemonsets": [format_daemonset(ds) for ds in dss.items], "count": len(dss.items)}

    elif name == "get_jobs":
        if all_namespaces:
            jobs = batch_v1.list_job_for_all_namespaces()
        else:
            jobs = batch_v1.list_namespaced_job(namespace)
        return {"jobs": [format_job(job) for job in jobs.items], "count": len(jobs.items)}

    elif name == "get_cronjobs":
        if all_namespaces:
            cronjobs = batch_v1.list_cron_job_for_all_namespaces()
        else:
            cronjobs = batch_v1.list_namespaced_cron_job(namespace)
        return {"cronjobs": [format_cronjob(cj) for cj in cronjobs.items], "count": len(cronjobs.items)}

    elif name == "get_resource_quotas":
        if all_namespaces:
            rqs = core_v1.list_resource_quota_for_all_namespaces()
        else:
            rqs = core_v1.list_namespaced_resource_quota(namespace)
        return {"resource_quotas": [format_resource_quota(rq) for rq in rqs.items], "count": len(rqs.items)}

    elif name == "get_limit_ranges":
        if all_namespaces:
            lrs = core_v1.list_limit_range_for_all_namespaces()
        else:
            lrs = core_v1.list_namespaced_limit_range(namespace)
        return {"limit_ranges": [format_limit_range(lr) for lr in lrs.items], "count": len(lrs.items)}

    elif name == "get_horizontal_pod_autoscalers":
        if all_namespaces:
            hpas = autoscaling_v1.list_horizontal_pod_autoscaler_for_all_namespaces()
        else:
            hpas = autoscaling_v1.list_namespaced_horizontal_pod_autoscaler(namespace)
        return {"horizontal_pod_autoscalers": [format_hpa(hpa) for hpa in hpas.items], "count": len(hpas.items)}

    else:
        return {"error": f"Unknown tool: {name}"}


# Health check endpoint
async def health(request):
    """Health check endpoint."""
    try:
        # Quick check - list namespaces to verify connection
        core_v1.list_namespace(limit=1)
        return JSONResponse({"status": "healthy", "kubernetes": "connected"})
    except Exception as e:
        return JSONResponse({"status": "unhealthy", "error": str(e)}, status_code=503)


# Create Starlette app with SSE transport
sse_transport = SseServerTransport("/messages/")

async def handle_sse(request):
    """Handle SSE connection."""
    async with sse_transport.connect_sse(
        request.scope, request.receive, request._send
    ) as streams:
        await mcp_server.run(
            streams[0], streams[1], mcp_server.create_initialization_options()
        )

async def handle_messages(scope, receive, send):
    """Handle POST messages - ASGI interface."""
    await sse_transport.handle_post_message(scope, receive, send)

app = Starlette(
    routes=[
        Route("/health", health),
        Route("/sse", handle_sse),
    ]
)

# Add the messages route as a raw ASGI mount
original_app = app

async def combined_app(scope, receive, send):
    """Combined app with raw ASGI messages handler."""
    if scope["type"] == "http" and scope["path"].startswith("/messages/"):
        await handle_messages(scope, receive, send)
    else:
        await original_app(scope, receive, send)

app = combined_app


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "3102"))
    logger.info(f"Starting Kubernetes MCP server on port {port}")
    uvicorn.run(app, host="0.0.0.0", port=port)
