# Supabase Edge Functions

This directory contains Supabase Edge Functions that run on Deno runtime.

## TypeScript Configuration

The functions use Deno-specific imports which may show TypeScript errors in your local development environment. This is normal and expected because:

1. **Deno Runtime**: These functions run on Supabase's Deno runtime, not Node.js
2. **URL Imports**: Deno uses URL imports (e.g., `https://deno.land/std@0.168.0/http/server.ts`)
3. **Local Development**: Your local TypeScript environment doesn't recognize Deno imports

## Error Resolution

To fix TypeScript errors:

1. **@ts-nocheck**: Added to function files to suppress Deno import errors
2. **TypeScript Config**: Relaxed strict mode for better compatibility
3. **VS Code Settings**: Configured to handle Deno imports properly

## Configuration Files

- `tsconfig.json` - TypeScript configuration for the functions
- `deno.json` - Deno-specific configuration (in function directories)
- `.vscode/settings.json` - VS Code settings to handle Deno imports
- `types.d.ts` - Type declarations for Deno environment

## Deployment

The functions will work correctly when deployed to Supabase, even if you see TypeScript errors locally.

## Current Functions

- `calculate-distance/` - Calculates distances using Google Maps API with fallback to Haversine formula

## Troubleshooting

If you still see TypeScript errors:
1. Press `Ctrl+Shift+P` → "TypeScript: Restart TS Server"
2. Or reload VS Code window: `Ctrl+Shift+P` → "Developer: Reload Window" 