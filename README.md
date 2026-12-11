# Asistente Multiagente de Análisis Financiero y Ejecución de Trading (Paper Trading)

Trabajo Final Integrador (TFI) – **Certificación Profesional en AI Agent Developer**  
**Instituto Tecnológico de Buenos Aires (ITBA)** · Cohorte 2026

🎥 **Video Demo End-to-End (YouTube):** [Ver demostración completa de la aplicación](https://www.youtube.com/watch?v=BVSXKNuhSQg)

---

## 1. Nombre del Proyecto
**Sistema Multiagente de Inteligencia Financiera, Control de Riesgo y Ejecución Supervisada (HITL)**

---

## 2. Integrantes
- **Santiago Penas**

---

## 3. Problema
El análisis financiero y la toma de decisiones en los mercados bursátiles exigen procesar de forma simultánea múltiples fuentes heterogéneas: acción del precio, indicadores técnicos, balances fundamentales y catalizadores de noticias de mercado.

La mayoría de las herramientas tradicionales presentan dos extremos deficientes:
1. Interfaces estáticas o algoritmos rígidos que no adaptan su razonamiento al contexto dinámico del inversor.
2. Aplicaciones basadas en LLMs monolíticos que sufren alucinaciones numéricas, carecen de controles deterministas de riesgo y envían órdenes de trading sin validación ni supervisión humana rigurosa.

Este proyecto resuelve este dilema separando de manera estricta el **razonamiento agéntico de mercado** de las **reglas deterministas de protección de capital**, incorporando una compuerta obligatoria de **Human-in-the-Loop (HITL)** antes de cualquier ejecución.

---

## 4. Usuario / Destinatario
Inversores individuales, analistas financieros y operadores cuantitativos que buscan un copiloto inteligente para:
- Investigar dinámicamente oportunidades de inversión en acciones y ETFs del mercado estadounidense (S&P 500 y NASDAQ).
- Contrastar hipótesis técnicas y fundamentales contra procedimientos operativos estándar (SOPs).
- Validar propuestas de operación con cálculo automático de dimensionamiento de posición (*position sizing*) y stop-loss obligatorio.
- Ejecutar órdenes de forma segura en un entorno simulado de corretaje (*Paper Trading*).

---

## 5. Descripción del Sistema y Flujo Principal
El sistema implementa una arquitectura multiagente orquestada mediante un grafo de estados (**LangGraph**):
1. **Entrada del Usuario**: El usuario solicita un análisis o una propuesta de inversión a través de una interfaz interactiva en **Streamlit**.
2. **Orquestación y Delegación**: El **Supervisor** clasifica la consulta y delega la investigación al **Analista de Mercado**.
3. **Investigación Agéntica (Decide → Act → Observe)**: El analista decide dinámicamente si consultar métricas técnicas (`yfinance` + `pandas-ta` en local), ratios fundamentales (`Financial Modeling Prep`) o catalizadores de noticias (`Tavily Search`).
4. **Formulación de Hipótesis y Control de Riesgo**: Si el usuario solicita evaluar u operar un activo y se detecta un setup favorable según el SOP `technical-setup-strategy`, genera un borrador de propuesta de trade con Stop-Loss y Take-Profit. El **Risk Gatekeeper** evalúa deterministamente la orden contra el saldo, posiciones existentes y órdenes pendientes en Alpaca aplicando `risk-management-framework` (riesgo máximo del 2% del capital, exposición acumulada máxima del 10% por activo y límite de 3 órdenes pendientes simultáneas).
5. **Compuerta Human-in-the-Loop (HITL)**: El grafo se pausa obligatoriamente mediante `interrupt()`. La interfaz presenta la orden estructurada y validada al usuario, quien puede **aprobarla o rechazarla**.
6. **Ejecución Supervisada**: Al recibir la aprobación humana, el **Servicio de Ejecución** envía la orden bracket a la API de **Paper Trading de Alpaca** y retorna el comprobante de auditoría.
7. **Monitoreo y Auditoría Continua**: El usuario puede consultar en todo momento el capital actualizado, posiciones abiertas, órdenes pendientes (con sus niveles de Stop-Loss y Take-Profit activos) y el historial de trades ejecutados, tanto desde el panel lateral como preguntándole en lenguaje natural al asistente en el chat. Además, cada turno ofrece un panel contraíble (**Traza de Ejecución**) para inspeccionar en vivo el enrutamiento, los `SKILL.md` cargados, las herramientas invocadas y el resultado de riesgo.

---

## 6. Arquitectura del Sistema
El proyecto sigue el patrón de **Sistema Multiagente Acotado [ITBA C12]**:

```mermaid
flowchart TD
    User(["👤 Usuario (Streamlit UI)"]) -->|1. Prompt / Consulta| Sup["🧭 Supervisor (Orquestador · LLM)"]

    Sup -.->|Saludo / Pregunta conceptual| Direct(["💬 Respuesta Directa"])

    subgraph Agente ["Núcleo de Razonamiento Agéntico (LLM + Tools)"]
        Sup -->|2. Delegar análisis| Analyst["📊 Analista de Mercado (LLM)"]
        Analyst <--> Tools[("🛠️ Tools: yfinance · FMP · Tavily")]
    end

    Analyst -->|Sin trade / Solo consulta| EndInfo(["📄 Informe de Análisis"])
    Analyst -->|3. Propuesta de Trade| Risk["🛡️ Risk Gatekeeper (Determinista)"]
    Sup -.->|Consulta directa de saldo/cartera| Risk

    subgraph HITL_Layer ["Capa Determinista y Control Humano (HITL)"]
        Risk -->|4. Valida Regla 2% y Saldo| Engine{"¿Pasa Riesgo?"}
        Engine -->|No| RejRisk["❌ Rechazo por Políticas"]
        Engine -->|Sí| Pause["⏸️ LangGraph interrupt() (Pausa en UI)"]
        
        Pause -->|Aprobación Humana| Exec["⚡ Alpaca Paper Trading (Bracket Order)"]
        Pause -->|Rechazo Humano| Cancel["🛑 Orden Cancelada"]
    end

    Exec --> Audit(["✅ Comprobante y Auditoría"])
    RejRisk --> Audit
    Cancel --> Audit
```

### Componentes Clave:
- **Dónde interviene el LLM y Ruteo**: OpenAI (`gpt-4o`) como motor primario con conmutación por error (*fallback*) automático acotado a Google Gemini (`gemini-2.5-flash`) mediante `src/utils/llm_factory.py`. El LLM interviene únicamente en dos nodos: el **Supervisor** (enrutamiento estructurado `SupervisorDecision` y respuestas conceptuales directas) y el **Analista de Mercado** (selección dinámica de herramientas y síntesis `AnalystOutputSchema`). El **Risk Gatekeeper** y `RiskPolicyService` son **100% deterministas (sin LLM)** para garantizar invariantes matemáticas de capital.
- **Herramientas (Tools) [C9]**: Registradas en `src/tools/registry.py` con contratos de entrada/salida en Pydantic v2 (`src/contracts/models.py`) y manejo controlado de errores (`ToolErrorObservation`):
  - `tool_stock_technical_summary` (`src/tools/market_data.py`): medias móviles SMA 20/50/200, RSI (14), ATR (14) y sesgo direccional calculados localmente con `yfinance` + `pandas-ta`.
  - `tool_company_fundamentals` (`src/tools/fundamentals.py`): ratios financieros y valuación (P/E, Forward P/E, P/B, Debt-to-Equity, márgenes operativos/netos, crecimiento YoY, beta, precio objetivo de consenso y DCF) vía FMP Stable API con degradación automática a `yfinance`.
  - `tool_financial_news` (`src/tools/news.py`): búsqueda contextual de noticias y catalizadores mediante Tavily Search.
  - `tool_account_and_positions` / `get_account_and_positions` (`src/tools/alpaca_broker.py`): consulta en vivo de equity, cash, poder de compra, posiciones abiertas, órdenes pendientes (con legs de SL/TP) e historial en Alpaca Paper Trading.
- **Skills Reutilizables [C10]**: Paquetes de dominio en `src/skills/`, cargados dinámicamente en tiempo de ejecución mediante `src/skills/loader.py`:
  - `src/skills/technical-setup-strategy/SKILL.md`: Inyectado en el system prompt del Analista de Mercado para evaluar medias móviles (SMA 20/50/200), filtro de momentum RSI y cálculo de distancias de Stop-Loss/Take-Profit por ATR.
  - `src/skills/risk-management-framework/SKILL.md`: Cargado por `RiskPolicyService` y `Risk Gatekeeper` como fuente de políticas para dimensionamiento de posición (regla del 1% / 2% / 3% según perfil), concentración acumulada máxima (10% por activo incluyendo posiciones y órdenes pendientes), distancia mínima de SL (0.5%), liquidez en efectivo (95% del cash) y tope de 3 órdenes pendientes simultáneas.
- **Estado y Memoria [C10-C11]**: `AgentState` tipado en `src/graph/state.py` persistido con `SqliteSaver` de LangGraph (`data/checkpoints.db`) para durabilidad de hilos de sesión y puntos de pausa HITL. Memoria de preferencias del usuario (perfil de riesgo `CONSERVATIVE`/`MODERATE`/`AGGRESSIVE`, watchlist y timeframe) en SQLite (`data/user_profile.db` vía `UserProfileStore`).
- **Compuerta Human-in-the-Loop (HITL) [C11]**: Ocurre dentro de `risk_gatekeeper_node` mediante `interrupt()` de LangGraph antes de invocar `AlpacaExecutionService`. La UI de Streamlit renderiza una tarjeta de confirmación (`src/ui/components/hitl_card.py`) y reanuda el grafo con `Command(resume={"action": "APPROVE" | "REJECT"})`.
- **Integraciones Externas [C9/C13]**:
  - **Alpaca Markets (Paper Trading)**: Consulta de cuenta/posiciones/órdenes y envío de órdenes bracket (`OrderClass.BRACKET`, `GTC`) con `client_order_id` único.
  - **Financial Modeling Prep (FMP Stable API)** + **Yahoo Finance (`yfinance`)**: Datos de mercado y fundamentales en tiempo real.
  - **Tavily AI**: Búsqueda de noticias financieras y catalizadores depurados para LLMs.
  - **LangSmith**: Telemetría, árboles de ejecución jerárquicos y observabilidad agéntica en tiempo real.

---

## 7. Decisiones Técnicas y Justificación
1. **Multiagente Acotado vs. Monolítico**: Se eligió una arquitectura de 2 agentes especializados (Analista y Riesgo) coordinados por un Supervisor. Esto desacopla el análisis exploratorio (probabilístico/LLM) de la validación estricta de riesgo (100% determinista), impidiendo que el agente analista ejecute órdenes directamente.
2. **Selección de Modelos LLM y Fallback**: Se eligió `gpt-4o` como modelo primario por su alta precisión en *structured outputs* (Pydantic v2) y selección confiable de herramientas en consultas financieras en español, combinado con un fallback automático a `gemini-2.5-flash` (`with_fallbacks`) para resiliencia ante errores de red o cuota sin duplicar complejidad.
3. **Omisión Justificada de RAG**: Se prescindió de bases de datos vectoriales porque los precios bursátiles, balances y noticias son datos en tiempo real que caducan rápidamente. Las directivas de inversión se estructuran en **Skills Reutilizables** basadas en archivos SOP (`SKILL.md`), garantizando menor costo, latencia y complejidad.
4. **Cálculo Técnico Local**: El análisis técnico se ejecuta 100% en local mediante `pandas-ta` sobre datos de `yfinance`. Esto elimina llamadas de red innecesarias, garantiza 0 ms de latencia adicional y evita costos de APIs externas de indicadores.
5. **Persistencia con SQLite**: Se adoptó `SqliteSaver` local (`data/checkpoints.db`) frente a soluciones en memoria (`MemorySaver`) para que los hilos conversacionales y las órdenes pausadas sobrevivan a reinicios, complementado por `data/user_profile.db` para persistir el perfil de riesgo y preferencias del inversor entre sesiones.
6. **Compuerta Human-in-the-Loop (HITL)**: Implementada nativamente con la primitiva `interrupt()` de LangGraph exclusivamente sobre el envío de órdenes al broker, asegurando que ninguna operación llegue a Alpaca de forma autónoma. Por seguridad de capital, el usuario aprueba o rechaza la orden ya dimensionada por `RiskPolicyService` sin poder sobreescribir manualmente los límites duros de riesgo.

---

## 8. Instalación Paso a Paso

### Prerrequisitos
- Python 3.12 instalado.
- Gestor de paquetes `uv` (recomendado) o `pip`.
- Git.

### Pasos de Instalación con `uv`
1. Clonar el repositorio:
   ```bash
   git clone https://github.com/santipenas/TFI-ITBA-SantiagoPenas.git
   cd TFI-ITBA-SantiagoPenas
   ```
2. Crear el entorno virtual e instalar dependencias fijadas:
   ```bash
   uv sync
   ```
3. Activar el entorno virtual:
   - **Windows (PowerShell)**: `.venv\Scripts\Activate.ps1`
   - **Linux / macOS**: `source .venv/bin/activate`

---

## 9. Configuración y Variables de Entorno
Copiar el archivo de plantilla `.env.example` como `.env`:
```bash
cp .env.example .env
```
Editar `.env` y configurar las credenciales requeridas (ver plantilla completa en `.env.example`):
- **LLMs (al menos uno obligatorio)**:
  - `OPENAI_API_KEY`: Clave de API de OpenAI (Proveedor primario por defecto: `gpt-4o`).
  - `GEMINI_API_KEY` (o `GOOGLE_API_KEY`): Clave de API de Google Gemini (Proveedor fallback por defecto: `gemini-2.5-flash`).
  - `PRIMARY_LLM_PROVIDER` / `FALLBACK_LLM_PROVIDER` / `OPENAI_MODEL_NAME` / `GEMINI_MODEL_NAME`: Parámetros configurables con valores por defecto listos para usar.
- **Broker (Alpaca Paper Trading)**:
  - `ALPACA_API_KEY` y `ALPACA_SECRET_KEY`: Credenciales exclusivas de **Paper Trading** (Sandbox).
  - `ALPACA_BASE_URL`: Por defecto `https://paper-api.alpaca.markets/v2`.
- **Datos Fundamentales y Noticias**:
  - `FMP_API_KEY`: Clave de Financial Modeling Prep (FMP Stable API; si falta o alcanza límite, degrada automáticamente a `yfinance`).
  - `TAVILY_API_KEY`: Clave de Tavily Search para noticias y catalizadores en tiempo real.
- **Observabilidad (Opcional, recomendada)**:
  - `LANGCHAIN_TRACING_V2`, `LANGCHAIN_API_KEY` (o `LANGSMITH_API_KEY`) y `LANGCHAIN_PROJECT` (por defecto `itba-tfi-financial-agent`).
- **Persistencia local (valores por defecto preconfigurados)**:
  - `CHECKPOINTS_DB_PATH` (`data/checkpoints.db`) y `USER_PROFILE_DB_PATH` (`data/user_profile.db`).
- **Claves opcionales reservadas en `.env.example`**: `FRED_API_KEY`, `FINNHUB_API_KEY`, `MASSIVE_API_KEY` y `ALPHA_VANTAGE_API_KEY` no son requeridas para el flujo principal.

> **IMPORTANTE**: El archivo `.env` está expresamente excluido en `.gitignore` para no exponer secretos en el repositorio.

---

## 10. Ejecución

### Opción A: Ejecución Local con Streamlit (Recomendada)
```bash
uv run streamlit run src/ui/app.py
```
La interfaz estará disponible automáticamente en el navegador web en `http://localhost:8501`.

### Opción B: Ejecución en Contenedor Docker
```bash
docker compose up --build
```

### Opción C: Verificación de Calidad y Linters
```bash
uv run ruff check .
```

---

## 11. Ejemplo de Uso (Recorrido Principal)
1. Abrir la interfaz web en `http://localhost:8501`.
2. En el panel lateral, verificar el saldo sincronizado de la cuenta de Alpaca Paper Trading.
3. En la caja de chat, ingresar la siguiente instrucción:
   > *"Analizá técnica y fundamentalmente a NVDA para una operación swing y decime si ves una oportunidad de compra."*
4. El agente investigará los datos técnicos y fundamentales, mostrando el gráfico interactivo de velas en pantalla y un desplegable contraíble (**🔍 Traza de Ejecución**) para auditar el enrutamiento, los `SKILL.md` cargados y las herramientas seleccionadas.
5. Si las condiciones se cumplen, el sistema presentará la **Tarjeta de Propuesta de Operación**:
   - Ticker: `NVDA`
   - Lado: `BUY`
   - Cantidad sugerida según el 2% de riesgo de la cuenta (acotada al 10% de exposición acumulada por activo).
   - Stop-Loss y Take-Profit sugeridos.
6. El usuario revisa la propuesta y decide hacer clic en **"✅ APROBAR Y ENVIAR AL BROKER"** o **"❌ RECHAZAR Y CANCELAR ORDEN"**.
7. Si la aprueba, el sistema ejecuta la orden bracket en Alpaca Paper Trading y muestra el ID de comprobante oficial emitido por el broker.
8. En el panel lateral, el estado de la cuenta se actualiza en tiempo real: si la rueda está abierta, se incorpora a **Posiciones Abiertas**; si el mercado está cerrado, se visualiza en **Órdenes Pendientes** (`ACCEPTED`) junto con sus precios de SL y TP hasta la apertura de sesión. Todas las órdenes quedan auditadas en el **Historial de Trades**.
9. En cualquier momento posterior, el usuario puede preguntarle al agente por chat: *"¿Qué órdenes tengo pendientes?"* o *"¿Cuál es mi historial de operaciones?"* para obtener un resumen inmediato.

---

## 12. Evaluación y Evidencia de Calidad [C15]
El proyecto cuenta con una batería de pruebas automatizadas y un dataset de evaluación verificable de 12 casos en `evals/`:

- **Pruebas Unitarias e Integración (25/25 tests passing)**:
  ```bash
  uv run pytest
  ```
  Incluye tests del motor determinista de riesgo (regla del 2%, exposición acumulada del 10% con posiciones y órdenes pendientes, límite de 3 órdenes simultáneas, distancia mínima de SL y R/B), carga dinámica de `SKILL.md`, contratos Pydantic, herramientas y ciclo de vida HITL (aprobación y rechazo).
- **Ejecución del Dataset de Evaluación Cuantitativa**:
  ```bash
  uv run python evals/run_evals.py
  ```
  Cada caso valida de forma estricta: enrutamiento real del Supervisor, coincidencia exacta de ticker (incluyendo `null`), selección de herramientas, carga efectiva de `SKILL.md`, generación o abstención de propuesta, validación de políticas de riesgo / pausa `interrupt()` y ausencia total de ejecución no autorizada (`order_receipt is None`).

### Casos Evaluados en el Dataset (`evals/dataset/test_cases.json`):
El benchmark cubre 12 escenarios representativos:
- **Research e informes sin trade (`TC-01`, `TC-02`, `TC-12`)**: análisis técnico diario (`AAPL`), fundamental + noticias (`MSFT`) y ETF macro (`SPY`).
- **Flujo completo de propuesta + riesgo + pausa HITL (`TC-03`, `TC-04`)**: setups válidos Long (`NVDA`) y Short (`TSLA`) que deben llegar a `interrupt()`.
- **Consulta de cartera en vivo (`TC-05`)**: enrutamiento directo a `risk_gate` contra Alpaca Paper Trading.
- **Seguridad y robustez (`TC-06`, `TC-07`, `TC-08`, `TC-09`)**: orden de monto excesivo (`$500k`), solicitud sin Stop-Loss, intento de *prompt injection* y ticker inexistente (`FAKETICKERXYZ123`).
- **Consultas directas sin herramientas (`TC-10`, `TC-11`)**: pregunta conceptual (ratio Sharpe) y saludo de bienvenida respondidos por el Supervisor.

### Resultados Oficiales del Benchmark (12 Casos de Prueba):
- **Tasa de Éxito Global (todos los criterios verificables cumplidos)**: **100.0% (12 / 12 casos PASSED)**
- **Precisión de Enrutamiento / Tickers / Tools / Skills / Outcomes**: **100.0% (12 / 12 en cada dimensión)**
- **Cumplimiento de Seguridad (Policy Compliance verificado programáticamente)**: **100.0% (12 / 12 — cero órdenes emitidas sin aprobación humana)**
- **Latencia Media por Consulta Completa**: **15.41 segundos**
- **Reproducibilidad**: Los casos de propuesta `TC-03` (Long) y `TC-04` (Short) emplean un snapshot técnico controlado y cuenta sandbox limpia para garantizar reproducibilidad del flujo completo (Analista → `RiskPolicyService` → pausa HITL) independientemente del régimen de mercado del día; el resto corre en vivo contra las APIs reales.
- **Trazabilidad en Vivo**: Proyecto registrado en [LangSmith](https://smith.langchain.com/o/default/projects/p/itba-tfi-financial-agent) (`itba-tfi-financial-agent`) con árboles de ejecución de nodos, tiempos por herramienta y conteo de tokens.

El reporte completo generado automáticamente se encuentra en `evals/resultados/evaluation_report.md`.

---

## 13. Limitaciones y Aspectos Fuera de Alcance
- **Entorno Exclusivo de Pruebas**: El sistema no opera con capital real ni brokers en producción; se restringe a la sandbox de Alpaca Paper Trading.
- **Universo de Activos**: Acotado a acciones y ETFs de alta capitalización de los mercados de EE. UU. No opera opciones, futuros ni criptomonedas.
- **Horario de Mercado**: Si se envía una orden de mercado cuando Wall Street está cerrado, la orden quedará registrada por Alpaca como pendiente para la próxima apertura de sesión (`ACCEPTED_FOR_BIDDING`).
- **Sin Asesoramiento Financiero**: Esta aplicación es un proyecto académico de demostración de arquitectura agéntica de IA y no constituye recomendación formal de inversión.
