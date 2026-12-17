.PHONY: instalar pruebas semana preview publicar

instalar:
	python3 -m venv .venv && .venv/bin/pip install -e .

pruebas:
	python3 -m unittest discover -s tests -t . -v

# procesa los últimos 7 días con la carpeta de vlog.toml
semana:
	python3 -m pipeline_vlog procesar --ultimos 7

preview:
	python3 -m pipeline_vlog preview --servir

publicar:
	python3 -m pipeline_vlog publicar
