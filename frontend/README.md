# Frontend SmartPQRS (React + TypeScript + Vite)

Aplicación web SPA activa de **SmartPQRS**, encargada tanto de la radicación pública ciudadana como del panel operativo y de auditoría para funcionarios (`ANALISTA`, `SUPERVISOR` y `MASTER`).

---

## Stack Tecnológico

- **Core:** React 18 (`^18.3.1`), TypeScript (`^5.7.2`), Vite (`^6.0.6`), React Router DOM v6 (`^6.28.0`).
- **UI y Estilos:** TailwindCSS v3 (`^3.4.17`), `tailwindcss-animate`, primitivas **Radix UI** (`Dialog`, `Select`, `Tabs`, `Switch`, `DropdownMenu`, `Collapsible`), `lucide-react`, `sonner` y `class-variance-authority`.
- **Datos y Estado:** TanStack Query v5 (`^5.62.0`), Zustand (`^5.0.2`, persistido en `localStorage` para sesión y tema), Axios (`^1.7.9`) con interceptores JWT y refresco automático de sesión en `src/api/client.ts`.
- **Formularios y Gráficas:** React Hook Form (`^7.54.2`), `@hookform/resolvers`, Zod (`^3.24.1`), Recharts (`^2.15.0`) y `date-fns` (`^4.1.0`).
- **Calidad y Accesibilidad:** ESLint, Prettier, Vitest + Testing Library + `axe-core`.

---

## Requisitos e Inicio Rápido

- **Node.js:** 20+ y `npm`.
- **Backend activo:** API FastAPI escuchando en `http://localhost:8000` (o la URL configurada en `VITE_API_BASE_URL`).

1. Configura `.env` a partir de `.env.example`:
   ```bash
   cp .env.example .env
   ```
   Variable requerida:
   - `VITE_API_BASE_URL=http://localhost:8000/api/v1` *(en despliegue unificado con FastAPI se compila con `/api/v1`)*.

2. Instala dependencias y levanta el servidor de desarrollo:
   ```bash
   npm install
   npm run dev
   ```

La interfaz quedará disponible en `http://localhost:5173`.

---

## Scripts Disponibles

| Script | Comando | Descripción |
|---|---|---|
| `npm run dev` | `vite` | Servidor de desarrollo con HMR |
| `npm run build` | `tsc -b && vite build` | Verificación de tipos TypeScript y build de producción en `dist/` |
| `npm run preview` | `vite preview --host 0.0.0.0 --port 4173` | Vista previa local del build de producción |
| `npm start` | `serve -s dist -l $PORT` | Servido estático de `dist/` en producción |
| `npm run lint` | `eslint . --max-warnings 0` | Linter estricto sin warnings |
| `npm run format` / `format:check` | `prettier ...` | Formateo y verificación de estilo |
| `npm run test:a11y` | `vitest run` | Pruebas automatizadas de accesibilidad con `axe-core` |

---

## Mapa de Rutas y Permisos (`src/App.tsx`)

### Públicas (`PublicLayout`)
- `/`: Página de inicio (`LandingPage`) con resumen de capacidades y accesos principales.
- `/radicar`: Wizard ciudadano en 3 pasos (`RadicarPage`) con validación Zod y entrega de número de radicado.
- `/login`: Inicio de sesión para funcionarios (`LoginPage`).

### Panel Administrativo (`AdminLayout`, requiere JWT mediante `RequireAuth`)
- `/admin/dashboard`: KPIs y gráficas Recharts de SLA, tipo, prioridad, área y fuente IA (`DashboardPage`).
- `/admin/pqrs`: Listado paginado y filtrable de PQRS (`PqrsListPage`).
- `/admin/pqrs/:id`: Detalle 360°, línea de tiempo `IA` vs `HUMANO`, historial de auditoría IA (solo `SUPERVISOR`/`MASTER`) y acciones auditadas de cambio de tipo, reasignación de área o prioridad (`PqrsDetailPage`).
- `/admin/alertas`: Monitor de solicitudes `OVERDUE` y `DUE_SOON` (`AlertsPage`).
- `/admin/areas`: Catálogo de áreas (`AreasPage`, accesible a `MASTER` y `SUPERVISOR`; edición restringida a `MASTER`).
- `/admin/funcionarios`: Creación de usuarios internos (`FuncionariosPage`, exclusivo `MASTER`).

---

## Estructura de Carpetas (`src/`)

```text
frontend/src/
├── api/          # Cliente Axios con refresh JWT y módulos (alerts, areas, auth, dashboard, pqrs)
├── components/   # Guards (RequireAuth, RequireRole), layouts (Public/Admin), comunes y UI Radix
├── lib/          # Utilidades de fechas, errores HTTP, etiquetas en español y clases CSS
├── pages/        # Vistas públicas y subcarpeta admin/
├── stores/       # Stores Zustand (authStore, themeStore)
├── test/         # Configuración Vitest y pruebas a11y con axe-core
└── types/        # Definiciones TypeScript alineadas con los contratos de la API
```

---

## Despliegue

- **Heroku (contenedor unificado):** el [Dockerfile](../Dockerfile) raíz compila este frontend y lo copia a `/app/static` para servirlo junto con FastAPI ([heroku.yml](../heroku.yml)).
- **Preview local del build:** ejecuta `npm run build` seguido de `npm run preview` (puerto `4173`).
