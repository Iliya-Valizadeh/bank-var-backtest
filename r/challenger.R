# A second calculation of the desk's capital and of every coverage test, in R.
#
# It reads the published daily results and sensitivities, works everything out again from the
# rule itself (OSFI CAR 2027 chapter 9, paragraph numbers below) and stops with an error if
# any number differs from the Python one by more than rounding.
#
#   Rscript r/challenger.R reports

suppressPackageStartupMessages(library(jsonlite))

folder <- commandArgs(trailingOnly = TRUE)
folder <- if (length(folder)) folder[1] else "reports"
input <- function(name) file.path(folder, name)

checked <- 0
check <- function(what, mine, published, within) {
  gap <- abs(mine - published)
  if (is.na(gap) || gap > within) {
    stop(sprintf("%s: R gives %s, Python published %s", what, mine, published))
  }
  checked <<- checked + 1
  invisible(mine)
}

# ---- Coverage tests ------------------------------------------------------------------------

loglik <- function(days, hits, p) {
  (if (hits > 0) hits * log(p) else 0) + (if (days > hits) (days - hits) * log1p(-p) else 0)
}

coverage <- function(result, limit, rate = 0.01) {
  hit <- result < -limit
  n <- length(hit)
  x <- sum(hit)
  kupiec <- 2 * (loglik(n, x, x / n) - loglik(n, x, rate))
  before <- factor(head(hit, -1), c(FALSE, TRUE))
  after <- factor(tail(hit, -1), c(FALSE, TRUE))
  pairs <- table(before, after)
  each <- sum(apply(pairs, 1, function(r) loglik(sum(r), r[[2]], r[[2]] / max(sum(r), 1))))
  bunching <- 2 * (each - loglik(sum(pairs), sum(pairs[, 2]), sum(pairs[, 2]) / sum(pairs)))
  list(
    exceptions = x,
    kupiec_p = pchisq(kupiec, 1, lower.tail = FALSE),
    christoffersen_ind_p = pchisq(bunching, 1, lower.tail = FALSE),
    christoffersen_cc_p = pchisq(kupiec + bunching, 2, lower.tail = FALSE)
  )
}

compare_coverage <- function(label, mine, published) {
  check(paste(label, "exceptions"), mine$exceptions, published$exceptions, 0)
  for (test in c("kupiec_p", "christoffersen_ind_p", "christoffersen_cc_p")) {
    check(paste(label, test), mine[[test]], published[[test]], 6e-5)
  }
  cat(sprintf("%-28s %4d exceptions  Kupiec p %.4f  Christoffersen p %.4f\n",
              label, mine$exceptions, mine$kupiec_p, mine$christoffersen_ind_p))
}

desk <- fromJSON(input("desk.json"))
daily <- read.csv(input("desk_daily.csv"))
compare_coverage("Desk", coverage(daily$result, daily$var), desk$daily)

book <- fromJSON(input("options_book.json"))
older <- read.csv(input("options_book_daily.csv"))
for (model in names(book$models)) {
  mine <- coverage(older$result, older[[paste0(model, "_var")]])
  compare_coverage(paste("Options book,", model), mine, book$models[[model]])
}

# ---- Capital -------------------------------------------------------------------------------

s <- read.csv(input("desk_sensitivities.csv"))
part <- function(name) s[s$part == name, ]
cases <- list(
  low = function(r) pmax(2 * r - 1, 0.75 * r), # paragraph 118
  medium = function(r) r,
  high = function(r) pmin(1.25 * r, 1)
)

# Paragraph 116. `ws` is a list with one vector of weighted sensitivities per bucket.
aggregate_linear <- function(ws, rho, gamma, case) {
  k2 <- mapply(function(w, r) {
    r <- case(r)
    diag(r) <- 1
    max(0, sum(outer(w, w) * r))
  }, ws, rho)
  total <- function(b) sum(k2) + case(gamma) * (sum(outer(b, b)) - sum(b^2))
  net <- vapply(ws, sum, numeric(1))
  value <- total(net)
  if (value < 0) value <- total(pmax(pmin(net, sqrt(k2)), -sqrt(k2)))
  sqrt(max(value, 0))
}

rates <- function(case) { # paragraphs 154 to 162
  weight <- c(`0.25` = 1.7, `0.5` = 1.7, `1` = 1.6, `2` = 1.3, `3` = 1.2, `5` = 1.1) / 100 / sqrt(2)
  buckets <- split(part("rates_delta"), part("rates_delta")$bucket)
  ws <- lapply(buckets, function(b) b$a * unname(weight[as.character(b$tenor)]))
  rho <- lapply(buckets, function(b) {
    pmax(exp(-0.03 * abs(outer(b$tenor, b$tenor, "-")) / outer(b$tenor, b$tenor, pmin)), 0.4)
  })
  aggregate_linear(ws, rho, 0.5, case)
}

spreads <- function(case) { # bucket 4, paragraphs 165 and 166, one issuer
  b <- part("credit_delta")
  rho <- ifelse(outer(b$tenor, b$tenor, "=="), 1, 0.65) *
    ifelse(outer(b$bucket, b$bucket, "=="), 1, 0.999)
  aggregate_linear(list(b$a * 0.03), list(rho), 0, case)
}

curvature <- function(name) { # one risk factor, so paragraph 117 is the larger positive loss
  max(part(name)$a, part(name)$b, 0)
}

one <- function(name, weight) abs(sum(part(name)$a)) * weight

default_risk <- function() { # paragraphs 224 to 238
  d <- setNames(part("default")$a, part("default")$bucket)
  company <- d[["bond"]] + d[["default_swap"]] # same issuer, same rank, both over a year
  members <- rep(d[["index_name"]], 500)
  loss <- c(company, members)
  weight <- c(0.06, rep(0.15, 500))
  long <- loss > 0
  benefit <- sum(loss[long]) / (sum(loss[long]) + sum(abs(loss[!long])))
  max(sum((loss * weight)[long]) - benefit * sum(abs(loss * weight)[!long]), 0)
}

parts <- lapply(cases, function(case) {
  c(
    rates_delta = rates(case),
    credit_delta = spreads(case),
    index_delta = one("index_delta", 0.15),
    dollar_delta = one("dollar_delta", 0.15 / sqrt(2)),
    index_vega = one("index_vega", min(0.55 * sqrt(2), 1)),
    index_curvature = curvature("index_curvature"),
    rates_curvature = curvature("rates_curvature")
  )
})
totals <- vapply(parts, sum, numeric(1)) # paragraph 119
worst <- names(which.max(totals))
published <- desk$last_evening$capital
stopifnot(worst == published$correlation_case)
for (name in names(parts[[worst]])) {
  check(paste("capital,", name), parts[[worst]][[name]], published$by_part[[name]], 0.51)
}
jump <- check("capital, default", default_risk(), published$by_part$default, 0.51)
total <- check("capital, total", totals[[worst]] + jump, published$total, 0.51)

cat(sprintf("Capital on %s: %.0f Canadian dollars, %s correlations\n",
            desk$last_evening$date, total, worst))
cat(sprintf("%d numbers recomputed in R, all equal to the published ones\n", checked))
