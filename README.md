# Customers Service

[![License](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](https://opensource.org/licenses/Apache-2.0)
[![Python](https://img.shields.io/badge/Language-Python-blue.svg)](https://python.org/)
[![CI Build](https://github.com/CSCI-GA-2820-FA26-001/customers/actions/workflows/ci.yml/badge.svg)](https://github.com/CSCI-GA-2820-FA26-001/customers/actions/workflows/ci.yml)
[![codecov](https://codecov.io/gh/CSCI-GA-2820-FA26-001/customers/branch/master/graph/badge.svg)](https://codecov.io/gh/CSCI-GA-2820-FA26-001/customers)

## Overview

The Customers service provides a REST API for creating, listing, reading,
updating, and deleting customer records.

It is built with Python, Flask, and SQLAlchemy, and uses PostgreSQL
in the development container.

## Development Setup

### Prerequisites

- Git
- Docker Desktop, installed and running
- Visual Studio Code with the Dev Containers extension

### Open the project

1. Clone the repository:

   ```bash
   git clone https://github.com/CSCI-GA-2820-FA26-001/customers.git
   cd customers
   ```

2. Open the `customers` folder in Visual Studio Code.

3. Open the Command Palette and select:

   ```text
   Dev Containers: Reopen in Container
   ```

4. Wait for the container setup to finish.

5. Open a terminal inside VS Code. The project directory inside the
   container is `/app`.

6. Install the project dependencies:

   ```bash
   make install
   ```

The development container configuration starts the application environment
and a PostgreSQL database, and forwards port 8080.

## Run the Service

Run the following command in the development container terminal:

```bash
make run
```

The service is available at:

```text
http://localhost:8080
```

Check the service information:

```bash
curl -i http://localhost:8080/
```

Expected response body:

```json
{
  "name": "Customers Service"
}
```

Press `Ctrl+C` in the service terminal to stop it.

## Run Tests and Code Checks

Run the automated tests:

```bash
make test
```

The required minimum test coverage is 95%.

Run the code style and quality checks:

```bash
make lint
```

Tests create and delete database records. Run them in the development
environment, using a database that contains no important customer data.

## Deploy to a Local Kubernetes Cluster

Deploy PostgreSQL, the service, and the ingress to the local k3d cluster, then verify them:

```bash
make deploy
make verify
```

### Upgrading an existing cluster

PostgreSQL now stores its data in the `pgdata` subdirectory of its volume.
On a cluster that already ran an earlier version, PostgreSQL starts with an
empty database in that subdirectory. The old database files stay on the volume,
but they are not migrated, so **existing customer data is no longer visible
to the service**. Export any data you need before you deploy.

The service creates its tables only when it starts. After `make deploy`,
restart the customers deployment once, then verify again:

```bash
kubectl --context k3d-nyu-devops rollout restart deployment/customers
kubectl --context k3d-nyu-devops rollout status deployment/customers
make verify
```

Without the restart, `make verify` fails because the tables do not exist yet.

### Database password

The database password is stored in the `postgres-creds` Secret (`k8s/postgres/secret.yaml`).
It is a development-only password for the class clusters. PostgreSQL applies it only when it
creates a new data directory. A database that was created before this change keeps its old
settings and still accepts logins without a password. The service still connects normally.
To require the password on an existing k3d cluster, delete the `postgres-data-customers-db-0`
PVC and deploy again. This deletes the local customer data.

## Tekton CD Pipeline

The `customers-pipeline` runs on OpenShift Pipelines. Every run clones the
repository and then runs these tasks:

1. `clone` - clone the repository into the shared workspace (`git-clone`).
2. `lint` and `test` - run in parallel: flake8 and pylint, and pytest with the 95%
   coverage threshold.
3. `build` - build the container image with Buildah and push it to the registry.
4. `deploy` - apply the `k8s/` manifests, wait for the rollout, and check `/health`
   through the OpenShift Route.
5. `bdd` - run the behave suite against the deployed Route.

The tasks are defined in `.tekton/tasks.yaml` and the pipeline in `.tekton/pipeline.yaml`.
The GitHub webhook trigger in `.tekton/events/` is configured separately.

### Prerequisites

- An OpenShift project with OpenShift Pipelines installed.
- The `git-clone` and `buildah` cluster tasks in the `openshift-pipelines` namespace.
- The application database from `k8s/postgres/`. The pipeline deploys only the service,
  not the database.
- The `pipeline` ServiceAccount. OpenShift Pipelines grants it the `pipelines-scc` SCC,
  and Buildah runs with the `vfs` storage driver, so no extra privileges are needed.
- The test task starts its own `postgres:15-alpine` sidecar, so it needs no test-database
  Secret.

### Apply the resources

```bash
kubectl apply -f .tekton/workspace.yaml
kubectl apply -f .tekton/tasks.yaml
kubectl apply -f .tekton/pipeline.yaml
```

### Start the pipeline manually

Set the image to your project's internal registry, then create the PipelineRun:

```bash
sed "s/IMAGE_NAMESPACE/$(oc project -q)/" .tekton/pipelinerun.yaml | oc create -f -
```

Or with the Tekton CLI:

```bash
tkn pipeline start customers-pipeline \
  --param image=image-registry.openshift-image-registry.svc:5000/$(oc project -q)/customers:latest \
  --param deployment-name=customers \
  --param container-name=customers \
  --workspace name=shared-workspace,claimName=pipeline-pvc
```

### Verify

```bash
tkn pipelinerun logs --last
ROUTE=https://$(oc get route customers -o jsonpath='{.spec.host}')
curl -fsS "$ROUTE/health"
```

A successful run reports every task as `Succeeded`. The `lint` and `test` tasks start at
the same time because both run after `clone`, and the `bdd` task runs the behave suite
against the Route.

## Customer Fields

| Field | Type | Description |
| --- | --- | --- |
| `id` | integer | Generated by the service when a customer is created |
| `first_name` | string | Required, non-empty first name |
| `last_name` | string | Required, non-empty last name |
| `email` | string | Required, non-empty email value |
| `address` | string or null | Optional; defaults to null |
| `active` | boolean | Optional; defaults to true |

POST and PUT requests must use `Content-Type: application/json`.
Both require `first_name`, `last_name`, and `email`.

For PUT requests, omitted optional fields are reset to their defaults:
`address` becomes null and `active` becomes true.

## API Endpoints

The REST API is served under the `/api` prefix. Interactive Swagger
documentation, including the request and response data models, is available at
`http://localhost:8080/apidocs/` and the OpenAPI document at
`http://localhost:8080/api/swagger.json`.

| Method | Endpoint | Description | Success status |
| --- | --- | --- | --- |
| GET | `/` | Get service information | 200 OK |
| GET | `/health` | Check the health of the service | 200 OK |
| POST | `/api/customers` | Create a customer | 201 Created |
| GET | `/api/customers` | List customers, optionally filtered | 200 OK |
| GET | `/api/customers/<id>` | Read a customer | 200 OK |
| PUT | `/api/customers/<id>` | Update a customer | 200 OK |
| DELETE | `/api/customers/<id>` | Delete a customer | 204 No Content |
| PUT | `/api/customers/<id>/activate` | Activate a customer | 200 OK |
| PUT | `/api/customers/<id>/deactivate` | Deactivate a customer | 200 OK |

The list endpoint accepts one of the query parameters `first_name`,
`last_name`, `email`, or `active` (`true` or `false`), for example
`/api/customers?last_name=Lovelace`.

Reading or updating a customer that does not exist returns 404 Not Found.
Deleting a customer that does not exist also returns 204 No Content.

Every error is returned as JSON, never as HTML. Errors have `status`, `error`,
and `message` fields. The one exception is reading a customer that does not
exist, which returns `{"error": "Customer not found"}`. An invalid query value
also includes an `errors` field that names the parameter.
Invalid customer data, an invalid query value, or an invalid id returns
400 Bad Request. POST or PUT requests with an unsupported content type return
415 Unsupported Media Type.

## API Examples

Keep the service running, and use a second terminal to execute these commands.

### Create a customer

```bash
curl -i -X POST http://localhost:8080/api/customers \
  -H "Content-Type: application/json" \
  -d '{
    "first_name": "Ada",
    "last_name": "Lovelace",
    "email": "ada@example.com",
    "address": "123 Example Street",
    "active": true
  }'
```

The response returns the created customer, including its generated `id`.
The `Location` response header contains the URL of the new customer.

For the remaining examples, replace `123` below with the actual `id`
returned by the POST request:

```bash
CUSTOMER_ID=123
```

Run the remaining commands in the same terminal so that this variable
remains available.

### List all customers

```bash
curl -i http://localhost:8080/api/customers
```

Returns a JSON array. If there are no customers, the array is empty: `[]`.

### Read a customer

```bash
curl -i "http://localhost:8080/api/customers/$CUSTOMER_ID"
```

### Update a customer

```bash
curl -i -X PUT "http://localhost:8080/api/customers/$CUSTOMER_ID" \
  -H "Content-Type: application/json" \
  -d '{
    "first_name": "Ada",
    "last_name": "Lovelace",
    "email": "ada.updated@example.com",
    "address": "456 Example Avenue",
    "active": false
  }'
```

Returns the updated customer.

### Delete a customer

```bash
curl -i -X DELETE "http://localhost:8080/api/customers/$CUSTOMER_ID"
```

A successful deletion returns 204 No Content with an empty response body.

Reading the same customer afterward returns 404 Not Found.

## Project Structure

| Path | Purpose |
| --- | --- |
| `.devcontainer/` | Development container and PostgreSQL configuration |
| `service/models.py` | Customer model, validation, and database operations |
| `service/routes.py` | REST API endpoints and Swagger documentation |
| `service/config.py` | Application configuration |
| `service/common/` | Shared status codes, logging, error handlers, and CLI commands |
| `tests/` | Automated tests and test data factories |
| `Pipfile` | Python dependencies managed with Pipenv |
| `Pipfile.lock` | Locked dependency versions |
| `Makefile` | Commands for installation, running, testing, and linting |
| `Procfile` | Service startup command |
| `wsgi.py` | Application entry point |

## License

Copyright (c) 2016, 2025 [John Rofrano](https://www.linkedin.com/in/JohnRofrano/). All rights reserved.

Licensed under the Apache License. See [LICENSE](LICENSE).

This repository is part of the New York University (NYU) masters class:
**CSCI-GA.2820-001 DevOps and Agile Methodologies**, created and taught by
[John Rofrano](https://cs.nyu.edu/~rofrano/), Adjunct Instructor,
NYU Courant Institute, Graduate Division, Computer Science,
and NYU Stern School of Business.