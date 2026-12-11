import js from '@eslint/js'
import globals from 'globals'
import reactHooks from 'eslint-plugin-react-hooks'
import reactRefresh from 'eslint-plugin-react-refresh'
import { defineConfig, globalIgnores } from 'eslint/config'

export default defineConfig([
  globalIgnores(['dist']),
  {
    files: ['**/*.{js,jsx}'],
    extends: [
      js.configs.recommended,
      reactHooks.configs.flat.recommended,
      reactRefresh.configs.vite,
    ],
    languageOptions: {
      globals: globals.browser,
      parserOptions: { ecmaFeatures: { jsx: true } },
    },
    rules: {
      // La regla base no ve el uso de componentes en JSX: se ignoran nombres
      // en mayúscula (componentes y constantes), como en la plantilla de Vite.
      'no-unused-vars': ['error', { varsIgnorePattern: '^[A-Z_]', argsIgnorePattern: '^[A-Z_]' }],
      // Regla nueva de react-hooks 7 (pensada para React Compiler): marca el patrón
      // useEffect(cargar, [cargar]) que usa toda la app para pedir datos a la API.
      // Cambiarlo implica otra librería de datos (React Query se descartó en el plan).
      'react-hooks/set-state-in-effect': 'off',
    },
  },
  {
    // Contextos (proveedor + hooks), el punto de entrada y archivos que exportan
    // catálogos junto al componente. La regla solo afecta la recarga en caliente.
    files: [
      'src/context/AuthContext.jsx',
      'src/auth/KeycloakGuard.jsx',
      'src/main.jsx',
      'src/components/polizas/DocumentosTab.jsx',
      'src/components/polizas/FiltrosPolizas.jsx',
      'src/pages/Siniestros/SiniestrosPage.jsx',
    ],
    rules: { 'react-refresh/only-export-components': 'off' },
  },
])
