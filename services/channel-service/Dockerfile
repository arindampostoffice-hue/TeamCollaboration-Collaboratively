FROM golang:1.22-alpine AS builder
WORKDIR /app
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 GOOS=linux go build -o /channel-service .

FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=builder /channel-service /channel-service
EXPOSE 8081
USER nonroot:nonroot
ENTRYPOINT ["/channel-service"]
