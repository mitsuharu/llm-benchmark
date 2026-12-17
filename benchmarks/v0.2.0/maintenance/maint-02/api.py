def quote(rows, discount=0):
    return max(0, sum(r['price']*r['qty'] for r in rows)-discount)
