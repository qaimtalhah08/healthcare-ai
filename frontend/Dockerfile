# ---------- Frontend: Next.js ----------
FROM node:20-alpine

WORKDIR /app

# Install dependencies first (better layer caching)
COPY package*.json ./
RUN npm install

# Copy the rest of the app
COPY . .

EXPOSE 3000

# Dev server (hot reload). For production: RUN npm run build + CMD npm run start
CMD ["npm", "run", "dev"]