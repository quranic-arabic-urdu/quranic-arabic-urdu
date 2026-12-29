Fonts: Amiri, Amiri Quran and Noto Nastaliq Urdu, SIL Open Font License (OFL-*.txt).
The .woff2 files are compressed copies of the .ttf files, served first on the website.
To remake them after changing a font:
  pip install fonttools brotli
  fonttools ttLib.woff2 compress -o NAME.woff2 NAME.ttf
