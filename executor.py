import subprocess

def run_exec(

    executable

):

    return subprocess.run(

        "./"+executable

    ).returncode