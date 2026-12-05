SCHEMA_CATALOG = """Tabela vendas.vendas: cada linha é um registro de venda de um produto.

Colunas:
- id (bigint): chave técnica; não use em respostas.
- source_file (text): arquivo de origem do registro; irrelevante para perguntas de negócio.
- sale_id (integer): número da venda dentro do arquivo de origem. NÃO é único na tabela; não use para contar vendas, use COUNT(*).
- product_name (text): nome do produto, em inglês e com capitalização inconsistente.
- price (numeric): preço unitário em reais, antes do desconto.
- discount_percent (numeric): desconto em percentual, de 0 a 100.
- quantity (integer): unidades vendidas.
- sale_date (date): data da venda.
- manufacturer (text): fabricante.
- branch_code (integer): código da filial (1 a 5). Não há tabela com os nomes das filiais.
- vendor_code (integer): código do vendedor (1 a 10). Não há tabela com os nomes dos vendedores.
- payment_form (integer): código da forma de pagamento (1 ou 2). O significado dos códigos não é conhecido.

Faturamento de uma venda = price * quantity * (1 - discount_percent / 100). Não existe coluna de valor total.
Os dados cobrem de 2025-01-01 a 2026-12-03."""
