def allocate(rows, discount):
    total = sum(r['price']*r['qty'] for r in rows)
    return {r['id']: round(discount*r['price']*r['qty']/total) for r in rows}
