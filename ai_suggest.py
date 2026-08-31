import os

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL   = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

LOCAL_MAP = [
    (["disk", "space", "storage"],        "df -h"),
    (["memory", "ram"],                   "free -h"),
    (["process", "cpu", "top"],           "htop"),
    (["list", "files", "directory"],      "ls -la"),
    (["network", "ports", "connections"], "ss -tulnp"),
    (["find", "locate", "search file"],   "find / -name '<name>' 2>/dev/null"),
    (["grep", "search text"],             "grep -rn '<pattern>' ."),
    (["docker", "containers"],            "docker ps -a"),
    (["logs", "log"],                     "tail -n 100 /var/log/syslog"),
    (["whoami", "current user"],          "whoami && id"),
    (["uptime"],                          "uptime"),
]


async def suggest_command(description: str):
    if OPENAI_API_KEY:
        try:
            return await _openai_suggest(description), "openai"
        except Exception as e:
            print(f"[AI] OpenAI failed, using local: {e}")
    return _local_suggest(description), "local"


def _local_suggest(description: str) -> str:
    desc = description.lower()
    for keywords, cmd in LOCAL_MAP:
        if any(k in desc for k in keywords):
            return cmd
    return f"echo 'No local match for: {description}'"


async def _openai_suggest(description: str) -> str:
    from openai import AsyncOpenAI
    client = AsyncOpenAI(api_key=OPENAI_API_KEY)
    resp = await client.chat.completions.create(
        model=OPENAI_MODEL,
        messages=[
            {"role": "system", "content": (
                "You are a Linux shell expert. Given a natural-language request, "
                "reply with ONLY a single bash command. No explanation, no "
                "markdown, no code fences.")},
            {"role": "user", "content": description},
        ],
        temperature=0, max_tokens=200)
    return resp.choices[0].message.content.strip().strip("`").strip()
