"""Start the CO-PLANT HTTP service on the port assigned by the host."""
import os

import uvicorn

from leaf_predictor import create_app

if __name__ == "__main__":
    uvicorn.run(create_app(), host="0.0.0.0", port=int(os.getenv("PORT", "8000")))
