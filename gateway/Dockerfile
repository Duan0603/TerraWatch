FROM nginx:1.25-alpine

COPY nginx.conf /etc/nginx/nginx.conf
# Story 4.50: the nginx image runs /docker-entrypoint.d/*.sh before nginx starts; strip CRLF from a Windows checkout
COPY cors-origins.sh /docker-entrypoint.d/40-cors-origins.sh
RUN sed -i 's/\r$//' /docker-entrypoint.d/40-cors-origins.sh && chmod +x /docker-entrypoint.d/40-cors-origins.sh

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
