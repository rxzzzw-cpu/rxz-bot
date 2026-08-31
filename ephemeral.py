import time
import docker


class EphemeralManager:
    def __init__(self, image: str, idle_minutes: float):
        self.image        = image
        self.idle_seconds = idle_minutes * 60
        self.client       = docker.from_env()
        self.containers: dict[int, tuple[str, float]] = {}

    def _name(self, user_id: int) -> str:
        return f"ephemeral-{user_id}"

    def get_or_create(self, user_id: int) -> str:
        name = self._name(user_id)
        try:
            c = self.client.containers.get(name)
            if c.status != "running":
                c.start()
        except docker.errors.NotFound:
            self.client.containers.run(
                self.image, name=name, detach=True, tty=True,
                command="tail -f /dev/null",
                labels={"managed-by": "cli-bot", "owner": str(user_id)})
        self.containers[user_id] = (name, time.monotonic())
        return name

    def destroy(self, user_id: int) -> bool:
        name = self._name(user_id)
        try:
            c = self.client.containers.get(name)
            c.stop(timeout=2)
            c.remove(force=True)
        except docker.errors.NotFound:
            pass
        except Exception as e:
            print(f"[EPHEMERAL] destroy error: {e}")
            return False
        self.containers.pop(user_id, None)
        return True

    def touch(self, user_id: int):
        if user_id in self.containers:
            name, _ = self.containers[user_id]
            self.containers[user_id] = (name, time.monotonic())

    def reap_idle(self):
        now    = time.monotonic()
        reaped = []
        for uid, (name, last) in list(self.containers.items()):
            if now - last > self.idle_seconds:
                self.destroy(uid)
                reaped.append((uid, name))
                print(f"[EPHEMERAL] Reaped idle container for user {uid}")
        return reaped
