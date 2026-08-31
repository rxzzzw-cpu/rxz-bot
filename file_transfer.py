import io
import tarfile
import docker


def put_file_to_container(container_name, data, filename, dest_dir="/tmp"):
    client    = docker.from_env()
    container = client.containers.get(container_name)
    tar_stream = io.BytesIO()
    with tarfile.open(fileobj=tar_stream, mode="w") as tar:
        info      = tarfile.TarInfo(name=filename)
        info.size = len(data)
        info.mode = 0o644
        tar.addfile(info, io.BytesIO(data))
    tar_stream.seek(0)
    return container.put_archive(dest_dir, tar_stream.read())


def get_file_from_container(container_name, path):
    client    = docker.from_env()
    container = client.containers.get(container_name)
    stream, _ = container.get_archive(path)
    tar_bytes = b"".join(chunk for chunk in stream)
    with tarfile.open(fileobj=io.BytesIO(tar_bytes)) as tar:
        members = tar.getmembers()
        if not members:
            raise FileNotFoundError(f"No file at {path}")
        member = members[0]
        if member.isdir():
            raise IsADirectoryError(f"{path} is a directory")
        f = tar.extractfile(member)
        if f is None:
            raise FileNotFoundError(f"Cannot extract {path}")
        return f.read(), member.name
