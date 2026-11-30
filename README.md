# FemCiutat watcher · Prat del Llobregat (Eixample Sud)

Cada día descarga la tabla de habitatges de
https://femciutat.cat/promocions-actuals/prat-del-llobregt, la compara con la del día anterior y envía un email con:

- 🔴 pisos **adjudicados** desde ayer
- 🟢 pisos que **vuelven a estar disponibles** (renuncias)
- ℹ️ pisos nuevos, otros cambios de estado y **documentos nuevos** (p. ej. un nuevo "Quadre d'adjudicació")
- la tabla de **disponibles hoy**, con enlace al plano PDF

Si la web cae o cambia de estructura, recibes un email de **⚠️ fallo** y el estado guardado no se toca. Así nunca te llegará un falso "se ha adjudicado todo".

## Puesta en marcha (≈15 min)

1. **Contraseña de aplicación de Gmail**: activa la verificación en 2 pasos y ve a https://myaccount.google.com/apppasswords. Genera una contraseña de 16 caracteres.
2. **Repo en GitHub**: crea un repo (puede ser privado) y sube esta carpeta.
3. **Secrets** (*Settings → Secrets and variables → Actions → New repository secret*):
   | Secret | Valor |
   |---|---|
   | `SMTP_USER` | tu.cuenta@gmail.com |
   | `SMTP_PASS` | la contraseña de aplicación |
   | `MAIL_TO` | `tu@correo.com,pareja@correo.com` |
4. *(Opcional)* En la pestaña *Variables*, crea `ONLY_ON_CHANGES=1` si solo quieres recibir correo cuando haya cambios.
5. **Primera ejecución**: ve a *Actions → FemCiutat daily check → Run workflow*. Esta primera vez guarda el estado base y te envía el listado actual.

A partir de ahí se ejecuta solo cada día a las 08:00 (09:00 en horario de verano). Para cambiar la hora, edita el `cron` en `.github/workflows/daily.yml`, que va en UTC.

## Uso local

```bash
pip install -r requirements.txt
python -m pytest -q                                   # tests contra el HTML real guardado
DRY_RUN=1 python main.py                              # descarga real, informe en out/report.html
HTML_FILE=tests/fixtures/page.html DRY_RUN=1 python main.py   # sin red
```

## Notas

- La clave de cada piso es la columna **Ordre** (01–45). La columna Planta tiene incoherencias en la web ("1a"/"1r", "2a"/"2n"), así que no sirve como identificador.
- `state/latest.json` es el snapshot más reciente y `state/history/AAAA-MM-DD.json` guarda el histórico diario. El commit diario además evita que GitHub desactive el cron, cosa que hace tras 60 días sin actividad en el repo.
- Otro proveedor SMTP: define `SMTP_HOST` y `SMTP_PORT` (587 → STARTTLS).
- Otra promoción de FemCiutat: define `TARGET_URL`. Todas usan la misma plantilla.
