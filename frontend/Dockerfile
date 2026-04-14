FROM node:20-slim

WORKDIR /app

COPY package*.json ./
RUN npm ci

COPY . .

ENV PORT=3000 \
    REACT_APP_API_URL="http://localhost:3001"

EXPOSE 3000

CMD ["npm", "start"]
