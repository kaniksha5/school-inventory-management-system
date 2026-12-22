from datetime import date, timedelta
from math import ceil
import json
import pandas as pd
from statsmodels.tsa.holtwinters import ExponentialSmoothing
from sqlalchemy import select
from .models import Item, Balance, Ledger, Order, OrderLine, Forecast, Recommendation

def scores(actual, predicted):
    a = sum(abs(x-y) for x,y in zip(actual,predicted))
    denom = sum(abs(x) for x in actual)
    return {"mae": a / len(actual) if len(actual) else None, "wape": a / denom if denom else None}

def forecast_item(db, item):
    today = date.today().replace(day=1)
    start = (pd.Timestamp(today) - pd.DateOffset(months=12)).date()
    rows = db.scalars(select(Ledger).where(Ledger.item_id == item.id, Ledger.kind == "OUT", Ledger.timestamp >= start)).all()
    index = pd.date_range(start, periods=12, freq="MS")
    series = pd.Series(0.0, index=index)
    for row in rows:
        month = pd.Timestamp(row.timestamp).tz_localize(None).to_period("M").to_timestamp()
        if month in series.index:
            series.loc[month] += row.quantity
    train, test = series.iloc[:10], series.iloc[10:]
    baseline = [float(train.iloc[-3:].mean())] * 2
    metrics = {"Moving average": scores(test.tolist(), baseline)}
    predictions = {"Moving average": baseline}
    future = {"Moving average": float(series.iloc[-3:].mean())}
    if (train > 0).sum() >= 4:
        try:
            fitted = ExponentialSmoothing(train.to_numpy(), trend="add", initialization_method="estimated").fit()
            p = [max(0., float(x)) for x in fitted.forecast(2)]
            metrics["Exponential smoothing"] = scores(test.tolist(), p)
            predictions["Exponential smoothing"] = p
            full = ExponentialSmoothing(series.to_numpy(), trend="add", initialization_method="estimated").fit()
            future["Exponential smoothing"] = max(0., float(full.forecast(1)[0]))
        except (ValueError, RuntimeError, FloatingPointError):
            metrics.pop("Exponential smoothing", None)
    best = min(metrics, key=lambda m: metrics[m]["mae"])
    monthly = future[best]
    balance = db.get(Balance, item.id)
    available = balance.on_hand - balance.reserved - balance.used
    lead = max(1, item.lead_days)
    horizon = date.today() + timedelta(days=lead + 31)
    incoming = sum(q-r for q,r in db.execute(select(OrderLine.quantity, OrderLine.received).join(Order).where(OrderLine.item_id == item.id, Order.status.in_(["Confirmed","Partial"]), Order.expected >= date.today(), Order.expected <= horizon)))
    lead_incoming = sum(q-r for q,r in db.execute(select(OrderLine.quantity, OrderLine.received).join(Order).where(OrderLine.item_id == item.id, Order.status.in_(["Confirmed","Partial"]), Order.expected >= date.today(), Order.expected <= date.today()+timedelta(days=lead))))
    demand = monthly * lead / 30.44
    shortage = max(0, ceil(demand - available - lead_incoming))
    quantity = max(0, ceil(demand + item.safety - available - lead_incoming))
    if quantity:
        quantity = max(quantity, item.minimum)
    recent = float(series.iloc[-3:].sum())
    held = balance.on_hand - balance.used
    mean_usage = float(series.mean())
    spread = float(series.std(ddof=0))
    peak = series.idxmax().strftime("%Y-%m") if mean_usage > 0 else None
    unusual = [{"month":d.strftime("%Y-%m"),"quantity":float(v)}
               for d,v in series.items() if spread > 0 and v > mean_usage + 2*spread]
    result = {"item_id": item.id, "model": best, "metrics": metrics, "monthly_demand": round(monthly,2), "lead_demand": round(demand,2), "available": available, "incoming": incoming, "lead_incoming": lead_incoming, "shortage": shortage, "risk": "High" if shortage else "Low", "period_days": lead, "reorder_point": round(demand+item.safety,2), "quantity": quantity, "underutilised": held > 0 and recent < .2 * held, "history": [{"month": d.strftime("%Y-%m"), "actual": float(v)} for d,v in series.items()], "test_predictions": predictions[best], "limitation": "Limited history; moving average used" if len(metrics)==1 else "", "explanation": "Lead-time demand plus safety stock, less available stock and confirmed incoming deliveries within lead time."}
    result.update({"peak_month":peak,"unusual_months":unusual,
                   "shortage_period_days":lead if shortage else None})
    record = Forecast(item_id=item.id, result=json.dumps(result))
    db.add(record)
    db.flush()
    db.add(Recommendation(forecast_id=record.id, quantity=quantity, explanation=result["explanation"]))
    return result

