/// <reference types="vite/client" />

/**
 * Typed environment variables — add every VITE_* key here so TypeScript
 * knows they exist and gives you autocomplete everywhere in the project.
 */
interface ImportMetaEnv {
  readonly VITE_API_URL: string;
  readonly VITE_POLLING_INTERVAL_MS: string;
  readonly VITE_WS_URL?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
