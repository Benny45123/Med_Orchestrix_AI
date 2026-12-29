import json
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.eval.run_benchmark import RESULTS_PATH, run_ablation_benchmark
from app.security.rbac import CurrentUser, get_current_user

router = APIRouter(prefix="/api/v1/eval", tags=["Evaluation & B0-B3 Benchmarks"])


@router.get("/summary")
def get_eval_summary(
    _user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    if RESULTS_PATH.exists():
        return json.loads(RESULTS_PATH.read_text(encoding="utf-8"))
    return run_ablation_benchmark(db)


@router.post("/run")
def trigger_eval_benchmark(
    _user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    return run_ablation_benchmark(db)
