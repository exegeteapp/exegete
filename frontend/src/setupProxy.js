const { createProxyMiddleware } = require("http-proxy-middleware");

module.exports = function (app) {
    // pathFilter rather than mounting on a path, which would strip the path before proxying
    app.use(
        createProxyMiddleware({
            target: "http://127.0.0.1:8000",
            changeOrigin: true,
            pathFilter: ["/api", "/docs", "/openapi.json"],
        }),
    );
};
