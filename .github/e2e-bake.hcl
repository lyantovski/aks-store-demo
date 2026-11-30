target "e2e" {
  matrix = {
    service = ["product-service", "order-service", "makeline-service", "store-admin", "store-front"]
  }
  name       = "e2e-${service}"
  inherits   = [service]
  tags       = ["aks-store-demo-${service}:latest"]
  cache-from = ["type=gha,scope=e2e-${service}"]
  cache-to   = ["type=gha,scope=e2e-${service},mode=max"]
}
