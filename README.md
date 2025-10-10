# demo-orquestador-PED-UVG
provisión, despliegue, monitoreo y reacción automática, usando Python + Terraform + AWS + Docker + monitoreo simple.

## Contexto de la demo

- Aprovisionar infraestructura (VPC, subred, instancias)

- Desplegar una aplicación (por ejemplo una API simple en Docker)

- Activar monitoreo básico y extraer métricas

- Reaccionar ante un cambio (por ejemplo escalar o reiniciar contenedor)

## Componentes que cubrimos

| Componente          | Tecnología/Servicio   | Descripción                                      |
|---------------------|-----------------------|--------------------------------------------------|
| Infraestructura | Terraform + python-terraform (o invocación Python de comandos Terraform) | Crear VPC, subred, instancias EC2, grupos de seguridad, outputs (IP pública, ID de instancias) |
| Despliegue de aplicación | docker SDK / Docker + paramiko / SSH remoto | Construir imagen Docker, copiar hacia la(s) instancia(s), desplegar contenedor, configuraciones necesarias (puertos, variables) |
| Monitoreo | Python (requests, psutil, métricas básicas) o CloudWatch (usando boto3) | Recoger métricas simples (por ejemplo CPU, latencia HTTP de la API) |
| Reacción automatizada | Python + boto3 / Terraform (o modularización) | Si la métrica supera cierto umbral, escalar: lanzar otra instancia o reiniciar contenedor |

## Estructura de la demo
- terraform/ contendrá los recursos de infraestructura (VPC, EC2, grupo de seguridad, etc.).

- app/ es la aplicación simple.

- orquestador.py es el script Python central que invoca Terraform, despliega la app, monitorea métricas y reacciona.

- requirements.txt las tipicas dependencias.

## Ejecución de la demo
 Para usar esta demo:
1. Configura tus credenciales AWS (aws configure) y permisos.
2. Coloca valores adecuados para AMI_ID, ruta SSH_KEY_PATH, usuario SSH, etc.
3. En terraform/, ejecuta terraform init antes de correr el orquestador.
    - correr terraform ```terraform apply -var-file="prod.tfvars"```
4. Instala dependencias: pip install -r requirements.txt.
5. Ejecuta python orquestador.py.
6. Observa cómo se aprovisiona la instancia, cómo se despliega la app, cómo se monitorea y cómo reacciona al umbral.
7. Cuando termines, destruye la infraestructura manualmente o con el comando terraform destroy.

## Entorno virtual Python
Se recomienda usar un entorno virtual para gestionar las dependencias de Python. Puedes crear y activar un entorno virtual con los siguientes comandos:

```bash
python3 -m venv .venv
source .venv/bin/activate  # En Windows usa `.venv\Scripts\activate`
pip install -r requirements.txt
```