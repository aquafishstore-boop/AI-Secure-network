FROM golang:1.21-alpine AS builder

WORKDIR /app
COPY go.mod go.sum ./
RUN go mod download

COPY main.go .
RUN CGO_ENABLED=0 go build -o ledger main.go

FROM alpine:3.19
RUN apk add --no-cache wget && adduser -D -H ledger
COPY --from=builder /app/ledger /usr/local/bin/ledger
USER ledger
EXPOSE 8545
CMD ["ledger"]
