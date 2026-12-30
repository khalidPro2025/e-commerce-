import { loadEnv, defineConfig } from '@medusajs/framework/utils'
loadEnv(process.env.NODE_ENV || 'development', process.cwd())
module.exports = defineConfig({
 projectConfig: {
 databaseUrl: process.env.DATABASE_URL,
 redisUrl: process.env.REDIS_URL,
 // Postgres reached by Docker service name has no TLS: disable forced SSL
 databaseDriverOptions: { connection: { ssl: false } },
 http: {
 storeCors: process.env.STORE_CORS!,
 adminCors: process.env.ADMIN_CORS!,
 authCors: process.env.AUTH_CORS!,
 jwtSecret: process.env.JWT_SECRET,
 cookieSecret: process.env.COOKIE_SECRET,
 }
 },
 admin: {
 // Vite dev server refuses unknown Host headers (403 "Blocked request")
 vite: (config: any) => ({
 ...config,
 server: {
 ...(config.server ?? {}),
 allowedHosts: ['admin.senegalnature.com', 'api.senegalnature.com', 'shop.senegalnature.com', 'localhost', '127.0.0.1'],
 },
 }),
 },
 modules: [
 {
 resolve: "@medusajs/medusa/payment",
 options: {
 providers: [
 {
 resolve: "./src/modules/wave-manual",
 id: "wave-manual",
 options: {
 walletNumber: "221782942962",
 merchantName: "Imane Shop",
 },
 },
 ],
 },
 },
 ],
})
