package main

import (
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"net/http"
	"os"
	"sync"
	"sync/atomic"
	"time"
)

type jsonRPCRequest struct {
	JSONRPC string          `json:"jsonrpc"`
	Method  string          `json:"method"`
	Params  json.RawMessage `json:"params"`
	ID      any             `json:"id"`
}

type jsonRPCResponse struct {
	JSONRPC string `json:"jsonrpc"`
	Result  any    `json:"result,omitempty"`
	Error   *rpcError `json:"error,omitempty"`
	ID      any    `json:"id"`
}

type rpcError struct {
	Code    int    `json:"code"`
	Message string `json:"message"`
}

type commitParams struct {
	AgentDID    string `json:"agent_did"`
	PayloadHash string `json:"payload_hash"`
	Attestation string `json:"attestation"`
}

type verifyParams struct {
	TxHash string `json:"tx_hash"`
}

type storedState struct {
	AgentDID    string `json:"agent_did"`
	PayloadHash string `json:"payload_hash"`
	Attestation string `json:"attestation"`
	CommittedAt string `json:"committed_at"`
}

var (
	blockNumber uint64
	stateStore  = make(map[string]storedState)
	stateMu     sync.RWMutex
)

func main() {
	port := os.Getenv("PORT")
	if port == "" {
		port = "8545"
	}

	mux := http.NewServeMux()
	mux.HandleFunc("/health", healthHandler)
	mux.HandleFunc("/", rpcHandler)

	addr := fmt.Sprintf(":%s", port)
	fmt.Printf("ledger-node listening on %s\n", addr)
	if err := http.ListenAndServe(addr, mux); err != nil {
		fmt.Fprintf(os.Stderr, "server error: %v\n", err)
		os.Exit(1)
	}
}

func healthHandler(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(http.StatusOK)
	_, _ = w.Write([]byte(`{"status":"ok"}`))
}

func rpcHandler(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost {
		http.Error(w, "method not allowed", http.StatusMethodNotAllowed)
		return
	}

	var req jsonRPCRequest
	if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
		writeRPCError(w, nil, -32700, "parse error")
		return
	}

	switch req.Method {
	case "eth_chainId":
		writeRPCResult(w, req.ID, "0x539")
	case "eth_blockNumber":
		writeRPCResult(w, req.ID, fmt.Sprintf("0x%x", atomic.LoadUint64(&blockNumber)))
	case "deai_commitState":
		handleCommitState(w, req)
	case "deai_verifyState":
		handleVerifyState(w, req)
	default:
		writeRPCError(w, req.ID, -32601, fmt.Sprintf("method not found: %s", req.Method))
	}
}

func handleCommitState(w http.ResponseWriter, req jsonRPCRequest) {
	var params commitParams
	if err := json.Unmarshal(req.Params, &params); err != nil {
		var arr []commitParams
		if err2 := json.Unmarshal(req.Params, &arr); err2 != nil || len(arr) == 0 {
			writeRPCError(w, req.ID, -32602, "invalid params")
			return
		}
		params = arr[0]
	}

	if params.AgentDID == "" || params.PayloadHash == "" || params.Attestation == "" {
		writeRPCError(w, req.ID, -32602, "agent_did, payload_hash, and attestation are required")
		return
	}

	txHash := randomTxHash()
	atomic.AddUint64(&blockNumber, 1)

	stateMu.Lock()
	stateStore[txHash] = storedState{
		AgentDID:    params.AgentDID,
		PayloadHash: params.PayloadHash,
		Attestation: params.Attestation,
		CommittedAt: time.Now().UTC().Format(time.RFC3339),
	}
	stateMu.Unlock()

	writeRPCResult(w, req.ID, map[string]string{"tx_hash": txHash})
}

func handleVerifyState(w http.ResponseWriter, req jsonRPCRequest) {
	var params verifyParams
	if err := json.Unmarshal(req.Params, &params); err != nil {
		var arr []verifyParams
		if err2 := json.Unmarshal(req.Params, &arr); err2 != nil || len(arr) == 0 {
			writeRPCError(w, req.ID, -32602, "invalid params")
			return
		}
		params = arr[0]
	}

	if params.TxHash == "" {
		writeRPCError(w, req.ID, -32602, "tx_hash is required")
		return
	}

	stateMu.RLock()
	record, ok := stateStore[params.TxHash]
	stateMu.RUnlock()

	if !ok {
		writeRPCError(w, req.ID, -32001, "state not found")
		return
	}

	writeRPCResult(w, req.ID, record)
}

func randomTxHash() string {
	b := make([]byte, 32)
	_, _ = rand.Read(b)
	return "0x" + hex.EncodeToString(b)
}

func writeRPCResult(w http.ResponseWriter, id any, result any) {
	w.Header().Set("Content-Type", "application/json")
	_ = json.NewEncoder(w).Encode(jsonRPCResponse{
		JSONRPC: "2.0",
		Result:  result,
		ID:      id,
	})
}

func writeRPCError(w http.ResponseWriter, id any, code int, message string) {
	w.Header().Set("Content-Type", "application/json")
	_ = json.NewEncoder(w).Encode(jsonRPCResponse{
		JSONRPC: "2.0",
		Error:   &rpcError{Code: code, Message: message},
		ID:      id,
	})
}
