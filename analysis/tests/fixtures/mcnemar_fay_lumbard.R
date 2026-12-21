# specs/tables.md M7: the reference fixture of R26, written once.
# Usage: Rscript mcnemar_fay_lumbard.R <path of exact2x2's R/mcnemarExactDP.R> <output CSV>
# The file is sourced alone (it uses base R only); its SHA-256 is recorded beside the output.
args <- commandArgs(trailingOnly = TRUE)
source(args[1])
rows <- list()
for (m in 16:20) for (b in 0:m) for (c in 0:(m - b)) {
  r <- mcnemarExactDP(x = b, m = b + c, n = m, nullparm = 0, alternative = "two.sided",
                      conf.level = 0.9875, nmc = 0)
  rows[[length(rows) + 1]] <- sprintf("%d,%d,%d,%.17g,%.17g,%.17g", m, b, c,
                                      r$conf.int[1], r$conf.int[2], r$p.value)
}
writeLines(c("m,b,c,lower,upper,p", unlist(rows)), args[2], sep = "\n")
