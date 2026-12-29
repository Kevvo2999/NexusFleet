FROM node:24-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build

FROM nginx:1.30-alpine
ENV NGINX_ENVSUBST_FILTER=^(MINIO|FIREBASE)_ \
    MINIO_PUBLIC_URL=http://localhost:9000 \
    FIREBASE_PROJECT_ID=sin-configurar \
    FIREBASE_WEB_API_KEY=
COPY nginx.conf /etc/nginx/templates/default.conf.template
COPY --from=build /app/dist/web/browser /usr/share/nginx/html
EXPOSE 80
