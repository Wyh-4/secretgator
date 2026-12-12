/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_DR_DEV_API?: string;
  readonly VITE_DR_DEV_TOKEN?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
