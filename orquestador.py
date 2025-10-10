# ! coordina todo: invoca Terraform, construye la imagen Docker,
# ! conecta por SSH, arranca la aplicación, monitorea una métrica
# ! y reacciona si se supera un umbral.
import json
import os
import tarfile
import tempfile
import time
import subprocess
import requests
import boto3
from dotenv import load_dotenv
from paramiko import SSHClient, AutoAddPolicy
from python_terraform import Terraform

# Parámetros
TERRAFORM_DIR = "./terraform"
load_dotenv()
AMI_ID = os.environ.get("AMI_ID")
INSTANCE_TYPE = os.environ.get("INSTANCE_TYPE", "t3.small")
SSH_KEY_PATH = os.environ.get("SSH_KEY_PATH", "~/.ssh/id_rsa")
SSH_USER = "ubuntu" # depende de la AMI
DOCKER_IMAGE = "demo-python-app"
AWS_DEFAULT_REGION = os.environ.get("AWS_DEFAULT_REGION", "us-east-1")

def provisionar():
    tf = Terraform(working_dir=TERRAFORM_DIR)
    return_code, stdout, stderr = tf.apply(skip_plan=True, var={
        "ami_id": AMI_ID,
        "instance_type": INSTANCE_TYPE
    })
    if return_code != 0:
        raise RuntimeError(f"Terraform apply failed: {stderr}")
    # obtener el output
    output_result = tf.output(json=True)
    if isinstance(output_result, tuple):
        output_code, raw_outputs, output_err = output_result
        if output_code != 0:
            raise RuntimeError(f"Terraform output failed: {output_err}")
    else:
        raw_outputs = output_result
    if isinstance(raw_outputs, (bytes, str)):
        raw_outputs = json.loads(raw_outputs)
    public_ip = raw_outputs["public_ip"]["value"]
    return public_ip

def destruir_infraestructura():
    print("Iniciando terraform destroy...")
    destroy_cmd = [
        "terraform",
        "destroy",
        "-auto-approve",
        "-var",
        f"ami_id={AMI_ID}",
        "-var",
        f"instance_type={INSTANCE_TYPE}"
    ]
    try:
        subprocess.run(
            destroy_cmd,
            cwd=TERRAFORM_DIR,
            check=True,
        )
    except subprocess.CalledProcessError as exc:
        raise RuntimeError(f"Terraform destroy failed (exit {exc.returncode}). Revisa la salida previa para más detalles.") from exc
    print("Infraestructura destruida correctamente.")

def _run_remote_command(ssh, command, description="comando remoto"):
    stdin, stdout, stderr = ssh.exec_command(command)
    exit_status = stdout.channel.recv_exit_status()
    out = stdout.read().decode()
    err = stderr.read().decode()
    if exit_status != 0:
        raise RuntimeError(f"{description} falló (exit {exit_status}): {err or out}")
    if out:
        print(out)
    if err:
        print(err)

def _ensure_remote_docker(ssh):
    stdin, stdout, stderr = ssh.exec_command("command -v docker")
    exit_status = stdout.channel.recv_exit_status()
    if exit_status == 0:
        return
    print("Docker no encontrado en la instancia. Instalando...")
    install_steps = [
        "sudo apt-get update -y",
        "sudo apt-get install -y docker.io",
        "sudo systemctl enable --now docker"
    ]
    for step in install_steps:
        _run_remote_command(ssh, step, f"Ejecución de '{step}'")

def _package_app_directory():
    fd, tar_path = tempfile.mkstemp(suffix=".tar.gz")
    os.close(fd)
    app_dir = os.path.abspath("app")
    with tarfile.open(tar_path, "w:gz") as tar:
        tar.add(app_dir, arcname="app")
    return tar_path

def _upload_file(ssh, local_path, remote_path):
    sftp = ssh.open_sftp()
    try:
        sftp.put(local_path, remote_path)
    finally:
        sftp.close()

def desplegar_app(public_ip):
    # empaquetar código de la app y prepararlo para copiarlo a la instancia
    local_tar_path = _package_app_directory()
    remote_tar_path = "/tmp/demo_python_app.tar.gz"
    remote_build_dir = "/tmp/demo_python_app_build"
    image_tag = f"{DOCKER_IMAGE}:latest"

    # conectar por SSH a la instancia remota
    key_path = os.path.expanduser(SSH_KEY_PATH)
    if not os.path.isfile(key_path):
        raise FileNotFoundError(
            f"No se encontró la clave privada SSH en '{key_path}'. "
            "Configura la variable SSH_KEY_PATH en tu .env o genera una clave válida que coincida con la instancia AWS."
        )
    ssh = SSHClient()
    ssh.set_missing_host_key_policy(AutoAddPolicy())
    ssh.connect(public_ip, username=SSH_USER, key_filename=key_path)
    _ensure_remote_docker(ssh)

    try:
        print("Copiando código de la app a la instancia...")
        _upload_file(ssh, local_tar_path, remote_tar_path)
        _run_remote_command(ssh, f"rm -rf {remote_build_dir}", "Limpieza de carpeta de build previa")
        _run_remote_command(ssh, f"mkdir -p {remote_build_dir}", "Creación de carpeta de build")
        _run_remote_command(ssh, f"tar -xzf {remote_tar_path} -C {remote_build_dir}", "Desempaquetar código de la app")
        print("Construyendo imagen Docker en la instancia...")
        _run_remote_command(ssh, f"sudo docker build -t {image_tag} {remote_build_dir}/app", "Build Docker remoto")
        _run_remote_command(ssh, f"sudo rm -f {remote_tar_path}", "Limpieza de archivo comprimido")
        cmd_cleanup = "sudo docker rm -f demo-python-app || true"
        _run_remote_command(ssh, cmd_cleanup, "Eliminación de contenedor previo")
        cmd_run = f"sudo docker run -d --name demo-python-app --restart unless-stopped -p 5000:5000 {image_tag}"
        _run_remote_command(ssh, cmd_run, "Arranque del contenedor Docker")
    finally:
        if os.path.exists(local_tar_path):
            os.remove(local_tar_path)

# ! En el paso de reacción, si uptime excede el umbral, el orquestador se conecta otra vez vía SSH 
# ! y reinicia el contenedor Docker.
def monitorear_y_reaccionar(public_ip):
    umbral = 1.0  # artificial: latencia u métrica
    while True:
        try:
            resp = requests.get(f"http://{public_ip}:5000/metrics", timeout=3)
            data = resp.json()
            print("Métrica recibida:", data)
            # si alguna condición se cumple, reaccionar (por ejemplo reiniciar)
            if data.get("uptime", 0) > umbral:
                print("Métrica excede umbral, reiniciando contenedor...")
                # comando para reiniciar
                ssh = SSHClient()
                ssh.set_missing_host_key_policy(AutoAddPolicy())
                ssh.connect(public_ip, username=SSH_USER, key_filename=os.path.expanduser(SSH_KEY_PATH))
                ssh.exec_command("docker restart $(docker ps -q --filter ancestor=demo-python-app)")

                # ec2 = boto3.client("ec2", region_name=AWS_DEFAULT_REGION)
                # ec2.run_instances(ImageId=AMI_ID, InstanceType=INSTANCE_TYPE, MinCount=1, MaxCount=1, SecurityGroupIds=[...])
                break
        except Exception as e:
            print("Error al monitorear:", e)
        time.sleep(5)

def main():
    print("1. Provisionando infraestructura...")
    ip = provisionar()
    print("Instancia aprovisionada en IP:", ip)
    print("2. Desplegando app...")
    desplegar_app(ip)
    print("3. Monitoreo y reacción automática...")
    monitorear_y_reaccionar(ip)
    print("Demo finalizada.")
    # destruir_infraestructura()

if __name__ == "__main__":
    main()
