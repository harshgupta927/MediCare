# Run MediCare with Docker

This setup runs the existing Django application with Gunicorn and WhiteNoise. It connects to the existing PostgreSQL database through `DATABASE_URL`; Compose does not create a database service.

## Files

- `Dockerfile` builds a Python 3.12 slim image, installs `requirements.txt`, collects static files, runs as a non-root user, and starts `config.wsgi:application` with Gunicorn on port 8000.
- `.dockerignore` prevents local secrets, Git history, virtual environments, SQLite files, uploaded media, PDFs, caches, and IDE files from entering the build context.
- `docker-compose.yml` defines the Django service, reads `.env` at runtime in raw mode, persists container uploads in a named volume, and leaves the Supabase database external.
- `.compose.env` contains only non-secret Compose interpolation settings. Commands use it so Compose does not parse `$` characters inside the Supabase URL in `.env`.
- `.env.example` is a placeholder for creating a local `.env`. It contains no real credentials.
- `config/settings.py` enables WhiteNoise, sets `STATIC_ROOT`, and configures compressed manifest static storage. Existing PostgreSQL URL parsing and SSL behavior are retained.

## Prerequisites

- Docker Desktop installed and running.
- Docker Compose v2.30.2 or newer (needed for raw `env_file` values).
- A valid `.env` in the project root containing a private `SECRET_KEY` and the existing Supabase PostgreSQL `DATABASE_URL`.

If you do not already have `.env`, copy the example:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Edit `.env` locally to set real values. Keep `DEBUG=False`. Set `ALLOWED_HOSTS` for your local host and any deployment host you intend to use. Do not paste credentials into commands, commit `.env`, or send it to Docker Hub.

## Build and run

Run these commands from the project root in PowerShell or the VS Code terminal:

```powershell
docker compose --env-file .compose.env config -q
docker compose --env-file .compose.env build
```

Apply pending Django migrations explicitly:

```powershell
docker compose --env-file .compose.env run --rm web python manage.py migrate
```

This command uses the configured `DATABASE_URL`. When that URL points to Supabase, migrations modify the Supabase schema. Review the migrations and confirm you intend to apply them before running the command. Container startup does not apply migrations automatically.

Start MediCare:

```powershell
docker compose --env-file .compose.env up -d
docker compose --env-file .compose.env ps
```

Open <http://127.0.0.1:8000/>. Check recent logs with:

```powershell
docker compose --env-file .compose.env logs --tail 100 web
```

Check Django configuration inside the container:

```powershell
docker compose --env-file .compose.env run --rm web python manage.py check
```

Stop and remove the container and Compose network while preserving uploaded media:

```powershell
docker compose --env-file .compose.env down
```

The named `medicare_media` volume holds local uploads. `docker compose down --volumes` deletes that volume and its uploaded files; use it only when you intend to remove those files.

## Docker Hub

1. On Docker Hub, create a **public** repository named `medicare`.
2. Log in with your Docker Hub username. Use a Docker Hub access token when prompted for a password:

   ```powershell
   docker login --username harsh9909
   ```

3. Tag and push the locally built image:

   ```powershell
   docker tag medicare:local harsh9909/medicare:latest
   docker push harsh9909/medicare:latest
   ```

4. Pull the published image:

   ```powershell
   docker pull harsh9909/medicare:latest
   ```

5. Test it on a machine with a private `.env` containing `SECRET_KEY` and `DATABASE_URL`:

   ```powershell
   docker run --rm --name medicare-pull-test `
     -p 8000:8000 `
     --env-file .env `
     -e DEBUG=False `
     -v medicare_media_test:/app/media `
     --security-opt no-new-privileges:true `
     --cap-drop ALL `
     harsh9909/medicare:latest
   ```

   Then open <http://127.0.0.1:8000/>. Stop the test with `Ctrl+C`.

The published image is available at <https://hub.docker.com/r/harsh9909/medicare>. Do not bake secrets into the image or pass them as Docker build arguments.

## Render deployment

The Docker files do not replace or change Render's deployment method. The Django settings change adds WhiteNoise and `STATIC_ROOT`; make sure the Render build command runs `python manage.py collectstatic --noinput` (for example, `pip install -r requirements.txt && python manage.py collectstatic --noinput`) before deploying the updated code. Keep Render's existing Supabase `DATABASE_URL` and secret settings in Render's environment configuration, not in the repository.

## Troubleshooting

- **Docker daemon unavailable or access denied:** Start Docker Desktop and wait until its engine is running. On managed Windows systems, check Docker Desktop's named-pipe permissions.
- **Port 8000 is already in use:** Set `HOST_PORT=8001` in `.compose.env`, then use <http://127.0.0.1:8001/>.
- **`SECRET_KEY` or `DATABASE_URL` missing:** Set both in the private project `.env`. The container exits with a clear message if either is empty.
- **Supabase connection timeout or authentication failure:** Verify the Supabase connection URL, password URL-encoding, network access, and that it uses PostgreSQL with SSL. The app's existing settings require SSL for PostgreSQL URLs.
- **Database relation/table missing:** Apply the project's migrations to the configured database after reviewing them: `docker compose --env-file .compose.env run --rm web python manage.py migrate`.
- **Static files missing:** Rebuild the image so `collectstatic` runs, and ensure the Render build command also collects static files when deploying there.
- **Compose complains about raw env files:** Upgrade Docker Desktop/Compose to v2.30.2 or newer. Raw mode protects special characters in the Supabase URL from Compose interpolation.
