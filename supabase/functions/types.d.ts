// Type declarations for Deno environment in Supabase Edge Functions

declare namespace Deno {
  export interface Env {
    get(key: string): string | undefined;
  }
  
  export const env: Env;
}

// Declare global Deno object
declare const Deno: {
  env: {
    get(key: string): string | undefined;
  };
}; 