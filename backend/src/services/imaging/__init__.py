"""Processamento de imagem (Fases 3 e 4). SÓ roda nos workers light e heavy (Dockerfile.worker): a API nunca importa
este pacote, porque a imagem dela não tem numpy científico, astropy, rawpy, sep etc.

- exif: EXIF dos RAW e JPEG (Python puro)
- io: leitura de RAW, FITS, TIFF e JPG para float32 (mosaico Bayer ou RGB)
- metrics: estrelas (SEP), HFR, FWHM, excentricidade, fundo e ruído
- stretch: stretch automático e gravação de previews
- stack: masters de calibração, calibração, debayer, alinhamento e integração
- process: tratamento "Auto-Cosmos" (gradiente, cor, stretch, denoise, saturação)
- graxpert / denoise: componentes opcionais, de uso não comercial (LICENSE_MODE=personal)
"""
