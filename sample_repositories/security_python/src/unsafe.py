"""Intentionally unsafe patterns for static security review evaluation."""
import pickle
import subprocess

def load_payload(payload: bytes):
    """Unsafe deserialization is intentional in this sample."""
    return pickle.loads(payload)

def run_command(command: list[str]):
    """Shell execution is intentional in this sample."""
    return subprocess.run(command, shell=True, check=False, capture_output=True)
