# Rscript examples/no_change.R 1 [CSV path or URL]
# In RStudio, source this file from the repository root. No packages required.
args <- if (interactive()) character() else commandArgs(trailingOnly = TRUE)
h <- if (length(args)) as.numeric(args[1]) else 1
stopifnot(is.finite(h), h >= 1, h <= 36, h == floor(h))
path <- "MasterFile_CDataM.csv"
if (!file.exists(path)) {
  path <- "https://raw.githubusercontent.com/SSEconomics/backcasted-crude-oil-prices/main/MasterFile_CDataM.csv"
}
if (length(args) >= 2) path <- args[2]
oil <- read.csv(path, na.strings = ".", stringsAsFactors = FALSE)
stopifnot(all(c("rac_average_rt", "rac_lastday_rt") %in% names(oil)))
period <- as.integer(substr(oil$Date, 1, 4)) * 12 + oil$month - 1
stopifnot(all(diff(period) == 1), all(oil$month %in% 1:12))
oil <- oil[period >= 1990 * 12, ]
stopifnot(nrow(oil) > h)
next_month <- (period[period >= 1990 * 12] + h)
ym <- function(x) sprintf("%04d-%02d", x %/% 12, x %% 12 + 1)
forecasts <- data.frame(origin = ym(next_month - h), target = ym(next_month))

# Hold the price at t fixed for t+h. The first input is the monthly target.
pair <- function(series, average, last) {
  y <- oil[[series]]
  actual <- c(y[(h + 1):length(y)], rep(NA_real_, h))
  avg <- oil[[average]]
  eom <- oil[[last]]
  use <- complete.cases(actual, avg, eom)
  stopifnot(any(use))
  data.frame(series = series, average = average, end_of_month = last,
             n = sum(use), msfe_average = mean((actual[use] - avg[use])^2),
             msfe_end_of_month = mean((actual[use] - eom[use])^2))
}
for (target in c("wti", "brent", "rac")) {
  y <- oil[[target]]
  forecasts[[paste0("actual_", target)]] <- c(y[(h + 1):length(y)], rep(NA_real_, h))
}
prices <- c("wti", "wti_lastday", "brent", "brent_lastday",
            "rac", "rac_lastday_expost", "rac_average_rt", "rac_lastday_rt")
forecasts[prices] <- oil[prices]
scores <- rbind(pair("wti", "wti", "wti_lastday"),
                pair("brent", "brent", "brent_lastday"),
                pair("rac", "rac", "rac_lastday_expost"),
                pair("rac", "rac_average_rt", "rac_lastday_rt"))
print(scores, row.names = FALSE, digits = 7)
print(tail(forecasts, 1), row.names = FALSE)
# Optional export
# write.csv(forecasts, "no_change_R.csv", row.names = FALSE, na = "")
