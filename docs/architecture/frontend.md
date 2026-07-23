# Frontend architecture

VizMind Studio uses React, TypeScript, Vite, TailwindCSS, React Router, TanStack
Query, Zustand, Axios, and Vega Embed.

```text
AppShell
  -> lazy route
  -> feature component
  -> TanStack Query hook
  -> Axios /api/v2 service
  -> common response envelope
```

## State ownership

- TanStack Query owns remote workflow and health data.
- Zustand owns UI state, current-session history, and settings.
- Components do not duplicate planning or validation logic.
- Vega Embed displays the renderer specification returned by the API.

## Routes

| Route | Purpose |
|---|---|
| `/` | Dashboard and current-session history |
| `/upload` | CSV, Excel, or JSON upload |
| `/workspace` | Natural-language query execution |
| `/workflows/:workflowId` | Visualization and audit details |
| `/settings` | Session-local settings |
| `/about` | Product architecture overview |

Production assets are compiled with Vite and served by the frontend container.
