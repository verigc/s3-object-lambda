# Amazon S3 Object Lambda Demo (DEA-C01)

Proyecto de ejemplo para demostrar Amazon S3 Object Lambda sobre un archivo CSV (`Person.csv`) y transformar la salida de `GetObject` sin crear copias derivadas.

## Objetivo

Cuando consultes `Person.csv` mediante **Object Lambda Access Point**, la Lambda enmascara:

- `AddressLine1`
- `AddressLine2`

Esto replica un caso real de protección de datos sensibles en tiempo de lectura.

## Arquitectura

1. Cliente hace `GetObject`.
2. Request entra por **S3 Object Lambda Access Point**.
3. Object Lambda invoca **AWS Lambda**.
4. Lambda obtiene el objeto original desde **Supporting Access Point** (uso técnico).
5. Lambda transforma CSV y devuelve respuesta modificada al cliente.

### Patrón enterprise implementado

Este proyecto deja dos rutas de consumo del mismo objeto:

- `ObjectLambdaAccessPointAlias`: vista enmascarada (externos).
- `InternalRawAccessPointAlias`: vista sin enmascarar (internos).

El `SupportingAccessPointAlias` se mantiene para backend de Object Lambda y no debería exponerse a consumidores.

## Estructura

- `template.yaml`: infraestructura SAM/CloudFormation.
- `src/app.py`: lógica de transformación y enmascaramiento.
- `src/requirements.txt`: dependencias.
- `samconfig.toml`: configuración base de SAM CLI.

## Prerrequisitos

- AWS CLI configurado (`aws configure`)
- SAM CLI instalado
- Permisos IAM para:
  - CloudFormation
  - Lambda
  - S3 Access Points / S3 Object Lambda
  - IAM PassRole (si aplica en tu organización)
- Un bucket S3 existente (en la misma cuenta/región del stack)

## Deploy

### 1) Build

```bash
sam build
```

### 2) Deploy guiado (primera vez)

```bash
sam deploy --guided
```

Parámetros clave:

- `ProjectName`: por ejemplo `dea-c01-object-lambda-demo`
- `ExistingDataBucketName`: bucket donde subirás `Person.csv`

### 3) Subir el CSV

```bash
aws s3 cp Person.csv s3://<TU_BUCKET>/Person.csv
```

## Prueba end-to-end

1. Obtén alias de access points desde los outputs del stack:

```bash
aws cloudformation describe-stacks \
  --stack-name dea-c01-object-lambda-demo \
  --query "Stacks[0].Outputs[].[OutputKey,OutputValue]" \
  --output table
```

2. Prueba vista enmascarada (externa) vía Object Lambda:

```bash
aws s3api get-object \
  --bucket <OBJECT_LAMBDA_AP_ALIAS> \
  --key Person.csv \
  transformed-person.csv
```

3. Prueba vista original (interna) vía Internal Raw AP:

```bash
aws s3api get-object \
  --bucket <INTERNAL_RAW_AP_ALIAS> \
  --key Person.csv \
  raw-person.csv
```

4. Verifica diferencia:

- `transformed-person.csv`: `AddressLine1` y `AddressLine2` enmascarados.
- `raw-person.csv`: valores originales.

## Simulación real con roles (externo vs interno)

La plantilla crea 2 roles de demo:

- `ExternalMaskedReadRoleArn`: solo puede leer por `ObjectLambdaAccessPointAlias`.
- `InternalRawReadRoleArn`: solo puede leer por `InternalRawAccessPointAlias`.

### 1) Obtener ARNs de roles y aliases

```bash
aws cloudformation describe-stacks \
  --stack-name dea-c01-object-lambda-demo \
  --query "Stacks[0].Outputs[].[OutputKey,OutputValue]" \
  --output table
```

### 2) Asumir rol externo y probar acceso enmascarado

```bash
aws sts assume-role \
  --role-arn <EXTERNAL_MASKED_READ_ROLE_ARN> \
  --role-session-name ext-masked-session
```

Exporta las credenciales temporales en tu shell y ejecuta:

```bash
aws s3api get-object \
  --bucket <OBJECT_LAMBDA_AP_ALIAS> \
  --key Person.csv \
  external-masked.csv
```

### 3) Con el mismo rol externo, probar acceso interno (debe fallar)

```bash
aws s3api get-object \
  --bucket <INTERNAL_RAW_AP_ALIAS> \
  --key Person.csv \
  should-fail.csv
```

### 4) Asumir rol interno y probar acceso crudo

```bash
aws sts assume-role \
  --role-arn <INTERNAL_RAW_READ_ROLE_ARN> \
  --role-session-name int-raw-session
```

Con esas credenciales:

```bash
aws s3api get-object \
  --bucket <INTERNAL_RAW_AP_ALIAS> \
  --key Person.csv \
  internal-raw.csv
```

### 5) Con rol interno, probar Object Lambda (debe fallar)

```bash
aws s3api get-object \
  --bucket <OBJECT_LAMBDA_AP_ALIAS> \
  --key Person.csv \
  should-fail-olap.csv
```

## Reglas recomendadas de acceso (IAM)

- Principales externos: permitir `s3:GetObject` solo sobre `ObjectLambdaAccessPoint`.
- Principales internos: permitir `s3:GetObject` sobre `InternalRawAccessPoint`.
- Denegar a externos acceso directo a bucket, `SupportingAccessPoint` e `InternalRawAccessPoint`.

## Limpieza

```bash
aws cloudformation delete-stack --stack-name dea-c01-object-lambda-demo
```

## Nota importante

Este ejemplo está enfocado en `GetObject` para mantener el demo simple y alineado a práctica de examen DEA-C01.

## Opción fallback (sin S3 Object Lambda)

Si tu cuenta no está habilitada para S3 Object Lambda, usa `template-fallback.yaml`.

Este template despliega:

- API Gateway (`/external/person.csv` y `/internal/person.csv`)
- Lambda (`src/api_handler.py`) que lee `Person.csv` de S3
- 2 roles de demo:
  - Externo: solo invoca `/external/person.csv` (enmascarado)
  - Interno: solo invoca `/internal/person.csv` (crudo)

### Deploy fallback

```bash
sam build --template-file template-fallback.yaml
sam deploy --guided --template-file template-fallback.yaml --capabilities CAPABILITY_NAMED_IAM
```

## Guía Completa de Pruebas (API Gateway Fallback)

Dado que este endpoint usa autenticación `AWS_IAM`, las peticiones HTTP deben ser firmadas con AWS SigV4. A continuación, se detalla el proceso completo para asumir los roles, exportar credenciales, realizar las solicitudes y limpiar la terminal.

### 1) Asumir el Rol Externo (Solo vista enmascarada)

#### A. Obtener credenciales temporales
Ejecuta el siguiente comando para asumir el rol de cliente externo (reemplaza `<EXTERNAL_API_CALLER_ROLE_ARN>` con el ARN del output de CloudFormation):
```bash
aws sts assume-role \
  --role-arn "<EXTERNAL_API_CALLER_ROLE_ARN>" \
  --role-session-name ext-session
```

#### B. Exportar credenciales en la terminal
Copia y pega en tu terminal los valores de `AccessKeyId`, `SecretAccessKey` y `SessionToken` devueltos en el JSON anterior:
```bash
export AWS_ACCESS_KEY_ID="ASIA..."
export AWS_SECRET_ACCESS_KEY="..."
export AWS_SESSION_TOKEN="..."
```

#### C. Invocar el endpoint externo (Debe ver enmascarado)
Ejecuta la llamada firmada con `curl` (reemplaza `<EXTERNAL_MASKED_ENDPOINT>` por el endpoint correspondiente de tus outputs):
```bash
curl --aws-sigv4 "aws:amz:us-east-1:execute-api" \
  --user "$AWS_ACCESS_KEY_ID:$AWS_SECRET_ACCESS_KEY" \
  --header "x-amz-security-token: $AWS_SESSION_TOKEN" \
  "<EXTERNAL_MASKED_ENDPOINT>" \
  -o external-masked.csv
```
O si prefieres usar `awscurl` (llamándolo con su ruta absoluta si no está en tu PATH):
```bash
~/.local/bin/awscurl --service execute-api "<EXTERNAL_MASKED_ENDPOINT>" -o external-masked.csv
```

#### D. Comprobar restricción (Debe fallar)
Si intentas llamar al endpoint interno con este rol, API Gateway denegará el acceso:
```bash
curl --aws-sigv4 "aws:amz:us-east-1:execute-api" \
  --user "$AWS_ACCESS_KEY_ID:$AWS_SECRET_ACCESS_KEY" \
  --header "x-amz-security-token: $AWS_SESSION_TOKEN" \
  "<INTERNAL_RAW_ENDPOINT>"
```

#### E. Limpiar credenciales temporales
Para volver a tu identidad principal de AWS, **debes borrar las variables exportadas de la terminal**:
```bash
unset AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY AWS_SESSION_TOKEN
```
> [!IMPORTANT]
> Si olvidas este paso de limpieza, tu terminal seguirá usando el rol de cliente externo y obtendrás errores de `AccessDenied` al ejecutar otros comandos de AWS en la consola (como `aws s3` o `aws cloudformation`).

---

### 2) Asumir el Rol Interno (Vista de datos originales)

#### A. Obtener credenciales temporales
Ejecuta el comando para asumir el rol de cliente interno (reemplaza `<INTERNAL_API_CALLER_ROLE_ARN>` con el ARN del output):
```bash
aws sts assume-role \
  --role-arn "<INTERNAL_API_CALLER_ROLE_ARN>" \
  --role-session-name int-session
```

#### B. Exportar credenciales en la terminal
Exporta el nuevo set de credenciales temporales en tu terminal:
```bash
export AWS_ACCESS_KEY_ID="ASIA..."
export AWS_SECRET_ACCESS_KEY="..."
export AWS_SESSION_TOKEN="..."
```

#### C. Invocar el endpoint interno (Debe ver crudo)
Ejecuta la llamada firmada para obtener los datos originales sin enmascarar:
```bash
curl --aws-sigv4 "aws:amz:us-east-1:execute-api" \
  --user "$AWS_ACCESS_KEY_ID:$AWS_SECRET_ACCESS_KEY" \
  --header "x-amz-security-token: $AWS_SESSION_TOKEN" \
  "<INTERNAL_RAW_ENDPOINT>" \
  -o internal-raw.csv
```
O con `awscurl`:
```bash
~/.local/bin/awscurl --service execute-api "<INTERNAL_RAW_ENDPOINT>" -o internal-raw.csv
```

#### D. Comprobar restricción (Debe fallar)
Si intentas llamar al endpoint externo con este rol, fallará debido a las políticas de seguridad:
```bash
curl --aws-sigv4 "aws:amz:us-east-1:execute-api" \
  --user "$AWS_ACCESS_KEY_ID:$AWS_SECRET_ACCESS_KEY" \
  --header "x-amz-security-token: $AWS_SESSION_TOKEN" \
  "<EXTERNAL_MASKED_ENDPOINT>"
```

#### E. Limpiar credenciales temporales al finalizar
```bash
unset AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY AWS_SESSION_TOKEN
```
