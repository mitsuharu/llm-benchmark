def refund(rows, discount, before, after):
    return sum(r['price']*(after.get(r['id'],0)-before.get(r['id'],0)) for r in rows)
