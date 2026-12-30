"""Temporary CI diagnostics (removed again once the platform faults are understood)."""
import io
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))
from analysis_ui.core.rbridge import r_environment, rscript_path  # noqa: E402

tmp = Path(tempfile.mkdtemp())
FONTS = Path(__file__).resolve().parents[2] / "backend" / "analysis_ui" / "fonts"


def r(code, env=None, args=(), inline=False):
    if inline:
        cmd = [rscript_path(), "--vanilla", "-e", code, *args]
    else:
        f = tmp / "s.R"
        f.write_text(code, encoding="utf-8")
        cmd = [rscript_path(), "--vanilla", str(f), *args]
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300,
                       env=env)
    print("returncode", p.returncode)
    print("stdout:", p.stdout[-4000:])
    print("stderr:", p.stderr[-4000:])


print("=== PIL", end=" ")
from PIL import features  # noqa: E402
print("raqm", features.check("raqm"), "fribidi", features.check("fribidi"))

print("=== R devices")
r("""
print(R.version.string); print(capabilities()); print(grSoftVersion())
for (dev in c("svg", "cairo_pdf", "cairo_ps", "quartz")) {
  f <- tempfile(); n <- length(dev.list()); cat("---", dev, "\\n")
  res <- withCallingHandlers(tryCatch({
    if (dev == "quartz") grDevices::quartz(type = "pdf", file = f) else get(dev, asNamespace("grDevices"))(f)
    if (length(dev.list()) > n) { plot(1:3); dev.off(); paste("ok, bytes", file.size(f)) } else "no device opened"
  }, error = function(e) paste("error:", conditionMessage(e))),
  warning = function(w) { cat("warning:", conditionMessage(w), "\\n"); invokeRestart("muffleWarning") })
  print(res)
}
""")

print("=== fonts in cairo_pdf / svg")
code = r"""
a <- commandArgs(TRUE); out <- a[1]; dir <- a[2]
suppressMessages(library(systemfonts))
for (fam in c("IBM Plex Mono", "Inter", "Montserrat", "Liberation Mono", "DejaVu Serif", "Arial")) {
  f <- file.path(out, paste0(gsub(" ", "", fam), ".pdf"))
  try({ grDevices::cairo_pdf(f, family = fam); plot.new(); text(0.5, 0.5, "Hamburgefonstiv 123 \u00b5\u03c1"); dev.off() })
}
"""
plain = r_environment()
conf = tmp / "fonts.conf"
import matplotlib  # noqa: E402
mpl_fonts = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
system = {"win32": "<dir>WINDOWSFONTDIR</dir><dir>WINDOWSUSERFONTDIR</dir>",
          "darwin": '<dir>/System/Library/Fonts</dir><dir>/Library/Fonts</dir><dir>~/Library/Fonts</dir>',
          }.get(sys.platform, '<include ignore_missing="yes">/etc/fonts/fonts.conf</include>')
conf.write_text(f'<?xml version="1.0"?><fontconfig>{system}<dir>{FONTS.as_posix()}</dir><dir>{mpl_fonts.as_posix()}</dir>'
                f'<cachedir>{(tmp / "fccache").as_posix()}</cachedir></fontconfig>', encoding="utf-8")
for label, env in (("plain", plain), ("with FONTCONFIG_FILE", dict(plain, FONTCONFIG_FILE=str(conf)))):
    out = tmp / label.split()[0]
    out.mkdir(exist_ok=True)
    print("---", label)
    r(code, env=env, args=(str(out), str(FONTS)))
    for p in sorted(out.glob("*.pdf")):
        names = sorted(set(re.findall(rb"/BaseFont\s*/([A-Za-z0-9+\-,]+)", p.read_bytes())))
        if not names:
            from pypdf import PdfReader
            names = [str(v.get_object()["/BaseFont"]) for v in PdfReader(p).pages[0]["/Resources"]["/Font"].values()]
        print(p.stem, names, p.stat().st_size)

print("=== reading an RDS file as the test does")
rds = tmp / "t.rds"
r('d <- data.frame(`Subject ID` = 1:2, Sex = factor(c("M", "F"), levels = c("M", "F")), check.names = FALSE); '
  'names(d)[2] <- "Gr\\u00f6\\u00dfe \\u00b5"; saveRDS(d, commandArgs(TRUE)[1])', args=(str(rds),))
probe = 'd <- readRDS(commandArgs(TRUE)[1]); cat(paste(names(d), collapse="|"), "\\n"); cat(class(d[[1]]), "\\n")'
print("--- inline -e")
r(probe, args=(str(rds),), inline=True)
print("--- from a script file")
r(probe, args=(str(rds),))

print("=== R's locale, and what the .rds export keeps of characters outside it")
print({k: v for k, v in os.environ.items() if k.startswith("LC_") or k in ("LANG", "LANGUAGE")})
r('str(l10n_info()); print(Sys.getlocale())')
import pandas as pd  # noqa: E402
from analysis_ui import exports  # noqa: E402

name = "Gr\u00f6\u00dfe \u03c1 \u2265 \u4e2d"
df = pd.DataFrame({name: [1.0, 2.0], "g": pd.Categorical(["\u03b2 cells", "\u00b5"], ["\u03b2 cells", "\u00b5"])})
try:
    rds.write_bytes(exports._data_rds(df))
    r('d <- readRDS(commandArgs(TRUE)[1]); for (x in c(names(d), levels(d$g), as.character(d$g))) print(utf8ToInt(enc2utf8(x)))',
      args=(str(rds),))
    print("expected", [[ord(c) for c in x] for x in (name, "g", "\u03b2 cells", "\u00b5")])
except Exception as exc:
    print("export failed:", exc)
