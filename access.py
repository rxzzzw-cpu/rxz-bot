def _role_ids(member) -> set:
    return {r.id for r in getattr(member, "roles", [])}


def is_admin(member) -> bool:
    # CORRECTION: the original `getattr(member.guild_permissions, "administrator",
    # False)` still evaluates `member.guild_permissions` eagerly, which raises
    # AttributeError for a plain discord.User (e.g. in DMs / user-app context,
    # where interaction.user has no guild_permissions attribute at all). Guard
    # the outer attribute access too so this is safe to call from any scope.
    perms = getattr(member, "guild_permissions", None)
    return bool(getattr(perms, "administrator", False)) if perms is not None else False


def has_terminal_access(member, cfg: dict) -> bool:
    if is_admin(member):
        return True
    allowed = set(cfg.get("allowed_role_ids") or [])
    if not allowed:
        return True
    return bool(_role_ids(member) & allowed)


def can_use_sudo(member, cfg: dict) -> bool:
    if is_admin(member):
        return True
    sudo = set(cfg.get("sudo_role_ids") or [])
    if not sudo:
        return False
    return bool(_role_ids(member) & sudo)


def combined_blocklist(global_list: list, cfg: dict) -> list:
    return list(global_list) + list(cfg.get("blocked_commands") or [])
