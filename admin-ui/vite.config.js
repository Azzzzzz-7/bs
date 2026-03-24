import { defineConfig, loadEnv } from 'vite'
import path from 'path'
import createVitePlugins from './vite/plugins'

// https://vitejs.dev/config/
export default defineConfig(({ mode, command }) => {
  const env = loadEnv(mode, process.cwd())
  const { VITE_APP_ENV } = env

  return {
    base: VITE_APP_ENV === 'production' ? '/' : '/',
    plugins: createVitePlugins(env, command === 'build'),
    resolve: {
      alias: {
        '~': path.resolve(__dirname, './'),
        '@': path.resolve(__dirname, './src')
      },
      extensions: ['.mjs', '.js', '.ts', '.jsx', '.tsx', '.json', '.vue']
    },
    server: {
      port: 3000,
      host: true,
      open: true,
      proxy: {
        '/dev-api': {
          target: 'http://localhost:8000/api',
          changeOrigin: true,
          rewrite: (p) => p.replace(/^\/dev-api/, ''),
          bypass(req, res, options) {
            const proxyURL = options.target + options.rewrite(req.url)
            console.log('proxyURL', proxyURL)
            req.headers['x-req-proxyURL'] = proxyURL
            res.setHeader('x-req-proxyURL', proxyURL)
          }
        },
        '/media': {
          target: 'http://localhost:8000',
          changeOrigin: true
        }
      }
    },
    css: {
      postcss: {
        plugins: [
          {
            postcssPlugin: 'internal:charset-removal',
            AtRule: {
              charset: (atRule) => {
                if (atRule.name === 'charset') {
                  atRule.remove()
                }
              }
            }
          }
        ]
      }
    }
  }
})
