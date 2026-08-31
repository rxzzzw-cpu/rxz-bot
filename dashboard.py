import os
import time
import threading

ENABLED = os.getenv("ENABLE_DASHBOARD", "false").lower() == "true"
PORT    = int(os.getenv("DASHBOARD_PORT", 8080))
TOKEN   = os.getenv("DASHBOARD_TOKEN", "")


def start_dashboard(bot, sessions, scheduler=None, ephemeral=None):
    if not ENABLED:
        return
    try:
        from fastapi import FastAPI, HTTPException, Depends
        from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
        import uvicorn
    except ImportError:
        print("[DASHBOARD] fastapi/uvicorn not installed; skipping")
        return

    app      = FastAPI(title="CLI Bot Dashboard")
    security = HTTPBearer()

    def auth(creds: HTTPAuthorizationCredentials = Depends(security)):
        if TOKEN and creds.credentials != TOKEN:
            raise HTTPException(401, "Bad token")

    @app.get("/health")
    def health():
        return {"status": "ok", "user": str(bot.user) if bot.user else None}

    @app.get("/sessions", dependencies=[Depends(auth)])
    def list_sessions():
        return [
            {"scope": key[0], "owner": key[1], "container": key[2],
             "alive": s.alive,
             "idle_seconds": round(time.monotonic() - s.last_activity, 1)}
            for key, s in sessions.items()]

    @app.post("/sessions/{scope}/{owner}/{container}/kill",
              dependencies=[Depends(auth)])
    def kill_session(scope: str, owner: int, container: str):
        key = (scope, owner, container)
        if key in sessions:
            sessions[key].close()
            del sessions[key]
            return {"status": "killed"}
        raise HTTPException(404, "Session not found")

    @app.get("/schedules", dependencies=[Depends(auth)])
    def list_schedules():
        if not scheduler:
            return []
        return [{"job_id": j.job_id, "channel_id": j.channel_id,
                 "container": j.container, "command": j.command,
                 "interval": j.interval} for j in scheduler.list()]

    def run():
        uvicorn.run(app, host="0.0.0.0", port=PORT, log_level="warning")

    threading.Thread(target=run, daemon=True).start()
    print(f"[DASHBOARD] Running on :{PORT}")
