# Stage 1: build the React app with Node. The final image contains only the built files, not Node.
FROM node:24-alpine AS build
WORKDIR /ui
# Only the package files first, so the npm ci layer is cached until the dependencies change.
COPY ui/package.json ui/package-lock.json ./
# npm ci installs exactly what package-lock.json says, so builds are repeatable.
RUN npm ci
COPY ui ./
RUN npm run build

# Stage 2: nginx serves the built files and proxies /api to the API container.
FROM nginx:1.27-alpine
COPY docker/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /ui/dist /usr/share/nginx/html