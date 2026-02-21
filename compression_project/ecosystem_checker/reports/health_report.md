# NoStall Ecosystem Health Report

**Generated:** 2025-11-17 18:48:53

## Health Score: [FAIR] **86/100**

---

## Test Results

### [OK] hub_health

- **Status Code:** `200`
- **Response Time:** `0.01s`
- **Response:**
```json
{
  "status": "ok",
  "service": "hub",
  "timestamp": "2025-11-17T18:48:48.826830"
}
```

### [OK] commander_health

- **Status Code:** `200`
- **Response Time:** `0.92s`
- **Response:**
```json
{
  "status": "ok",
  "service": "commander"
}
```

### [WARN] commander_run

- **Status Code:** `500`
- **Response Time:** `4.08s`
- **Response:**
```json
{
  "detail": "503: No Clarify Mini with depth 0 available"
}
```

### [OK] projectmap_health

- **Status Code:** `200`
- **Response Time:** `0.00s`
- **Response:**
```json
{
  "status": "ok",
  "mini": "project_map",
  "root": "C:\\Users\\kuron\\Desktop\\gemini_test\\compression_project",
  "cache_exists": true
}
```

### [OK] clarify_health

- **Status Code:** `200`
- **Response Time:** `0.00s`
- **Response:**
```json
{
  "status": "ok",
  "service": "mini_clarify_001",
  "role": "clarification_specialist",
  "version": "1.0.0"
}
```

---

## Summary

- **Total Tests:** 5
- **Passed:** 4
- **Failed:** 1
- **Health Score:** 86/100
