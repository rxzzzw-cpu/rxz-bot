import docker

STATUS_EMOJI = {
    "running": "🟢", "restarting": "🟡", "paused": "🟡", "created": "🟡",
    "exited": "🔴", "dead": "🔴",
}


def container_status(container_name: str) -> dict:
    client = docker.from_env()
    try:
        c     = client.containers.get(container_name)
        state = c.attrs.get("State", {})
        return {
            "name": container_name, "status": c.status,
            "health": state.get("Health", {}).get("Status", "none"),
            "running": state.get("Running", False),
            "started_at": state.get("StartedAt", ""),
            "emoji": STATUS_EMOJI.get(c.status, "⚪"),
        }
    except docker.errors.NotFound:
        return {"name": container_name, "status": "not_found",
                "running": False, "emoji": "⚫"}
    except Exception as e:
        return {"name": container_name, "status": "error", "detail": str(e),
                "running": False, "emoji": "⚪"}
