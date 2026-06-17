# Guion para video walkthrough — AW Client Report Portal

Duración objetivo: ~2 minutos | Formato: Loom / OBS, 1080p, pantalla completa

---

## 1. Home vacío (15s)

- Abre `http://localhost:5050`. Página inicial sin clientes.
- Señala la paleta navy/parchment y el logo de 3 círculos en la navbar.

> "Pantalla principal del portal. Equipo de 3 personas, sin login en v1 por scope del PRD."

---

## 2. Crear cliente (20s)

- Click en **"+ New Client"**.
- Llena campos: Client 1 (Name, DOB, SSN last-4), Client 2, inflow/outflow rates, insurance deductibles, trust address.
- Click **"Create Client"**.

> "Cada cliente tiene inflow y outflow estáticos — son rates fijos que casi nunca cambian, separados de los balances bancarios reales. Los deducibles de seguro alimentan el cálculo del Private Reserve target."

---

## 3. Cuentas automáticas (10s)

- Al hacer submit redirige al detalle del cliente.
- Señala las 3 cuentas Pinnacle que aparecen en Non-Retirement Accounts automáticamente: **Pinnacle Inflow**, **Pinnacle Outflow**, **Pinnacle Private Reserve**.

> "Tres cuentas Pinnacle se crean automáticamente al crear el cliente. Inflow y Outflow flotan cerca del piso de $1,000; Private Reserve acumula el excedente. Son parte del TCC como cuentas non-retirement."

---

## 4. Añadir cuentas manualmente (25s)

- En la sección **Retirement Accounts**, señala que el dropdown de Owner **no incluye "Joint"** — solo Client 1 y Client 2.
- Añade una IRA para Client 1 y un 401K para Client 2.
- Añade una cuenta non-retirement (Brokerage, joint).
- Añade el trust y una liability (mortgage con tasa de interés).

> "Retirement nunca puede ser joint — lo bloqueamos tanto en el UI como con validación server-side. Non-retirement, trust y liabilities se añaden desde el mismo formulario inline en la página del cliente."

---

## 5. Generar reporte trimestral (25s)

- Click en **"Generate New Report"**.
- Muestra que los campos de balance vienen **pre-llenados** con los valores del último trimestre (si ya hay un reporte previo) y los botones "Use last".
- Empieza a escribir balances. Señala cómo los **"Live Totals"** en el recuadro superior se actualizan en tiempo real mientras escribes.
- Click en **"Generate Report"**.

> "Live totals se recalculan via API cada vez que el usuario escribe un balance — debounced a 250ms. Si ya hay reportes previos, los valores del último trimestre se pre-cargan para que el equipo no tenga que reingresar todo desde cero."

---

## 6. Descargar PDFs (15s)

- En la página de resultado, click en **"Download SACS PDF"**. Ábrelo.
  - **Página 1:** Diagrama de 3 círculos (verde INFLOW → rojo OUTFLOW → azul PRIVATE RESERVE), flechas, valores.
  - **Página 2:** Private Reserve balance + target, Schwab/investment account.

- Click en **"Download TCC PDF"**. Ábrelo.
  - Señala los óvalos verdes de clientes, bubbles de retirement/non-retirement, trust oval central, caja de liabilities, y el total net worth.
  - Señala que el layout se adapta dinámicamente al número de cuentas.

> "SACS es un PDF de 2 páginas con el diagrama de cashflow y los balances de reserva. TCC es el net worth circle chart con bubbles que se acomodan solos sin importar cuántas cuentas tenga el cliente — el PRD dice 1-6 por categoría, y el algoritmo lo maneja."

---

## 7. Cierre: judgment calls y deploy (10s)

> "Algunas decisiones de ingeniería: sin sistema de auth porque el equipo son 3 personas — queda como follow-up. Sin exportación a Canva porque Rebecca explícitamente dijo que no lo quería. La página 2 del SACS es una reconstrucción del transcript de la llamada porque no había screenshot de referencia. El proyecto está listo para deploy en Railway con el Procfile y railway.json incluidos en el repo."

---

## Tips de grabación

- Usa **Loom** o **OBS**, 1080p, pantalla completa.
- Navegador limpio — sin otras pestañas ni bookmarks visibles.
- Habla despacio y claro; no intentes cubrir demasiado texto en pantalla.
- Si el tiempo se va largo, recorta la sección de añadir cuentas: muestra solo retirement y non-retirement, salta trust/liabilities.
- Ten el server corriendo antes de empezar a grabar: `python app.py`.
- Si usas datos de prueba, el E2E test en `/tmp/test_e2e.py` te deja la DB poblada con un cliente y cuentas de ejemplo listas para el reporte.
