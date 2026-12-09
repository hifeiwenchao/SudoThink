# 多阶段构建：Node 构建静态资源 -> Nginx 提供静态服务
FROM node:22-alpine AS builder

WORKDIR /app/frontend

# 按锁文件安装依赖，保持本地与 Docker 构建一致。
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund

COPY frontend/ ./
COPY nginx/conf.d/sudothink.conf /app/nginx/conf.d/sudothink.conf

ARG PUBLIC_SITE_URL=https://www.example.com
ARG ADMIN_SITE_HOST=
ARG VITE_API_BASE_URL=/api
ARG CDN_BASE_URL=
ARG OSS_STATIC_PREFIX=static
ARG VITE_ICP_NUMBER=
ENV VITE_API_BASE_URL=${VITE_API_BASE_URL}
ENV CDN_BASE_URL=${CDN_BASE_URL}
ENV OSS_STATIC_PREFIX=${OSS_STATIC_PREFIX}
ENV VITE_ICP_NUMBER=${VITE_ICP_NUMBER}

RUN npm run build


FROM nginx:1.27-alpine AS runtime

# 只保留本项目的构建产物，避免导出 CDN 资源时混入默认 HTML 页面。
RUN rm -f /usr/share/nginx/html/index.html /usr/share/nginx/html/50x.html
COPY --from=builder /app/frontend/dist /usr/share/nginx/html
COPY --from=builder /app/frontend/build/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=builder /app/frontend/build/sudothink.conf /opt/sudothink/sudothink.conf

EXPOSE 8100

CMD ["nginx", "-g", "daemon off;"]
