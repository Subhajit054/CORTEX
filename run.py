import uvicorn

if __name__ == "__main__":
    print("\n==========================================")
    print("  CORTEX COGNITIVE RUNTIME STARTING...")
    print("  Dashboard: http://127.0.0.1:8000")
    print("  API Docs : http://127.0.0.1:8000/docs")
    print("==========================================\n")
    uvicorn.run("backend.main:app", host="127.0.0.1", port=8000, reload=True)