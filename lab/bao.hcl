# Disposable, local-only lab. No production recovery or persistence.
cluster_addr = "https://127.0.0.1:8201"
api_addr = "http://127.0.0.1:8200"
listener "tcp" {
  address = "127.0.0.1:8200"
  tls_disable = true
}
storage "raft" {
  path = "/lab"
  node_id = "demo"
}
audit "file" "events" {
  options { file_path = "/lab/audit.jsonl" }
}
