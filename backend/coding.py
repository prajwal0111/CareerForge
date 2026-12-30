"""Static Python tracing exercises. Student input is only compared as text."""


def question(level, title, code, answer, hint, explanation):
    return dict(level=level, title=title, code=code, answer=answer,
                hint=hint, explanation=explanation)


# IDs are persistent activity keys. Never renumber published questions.
BANK = {
    "code1": question("Easy", "Sum even numbers", """total = 0
for n in [1, 2, 3, 4]:
    if n % 2 == 0:
        total += n
print(total)""", "6", "A remainder of zero means n is even.",
        "Only 2 and 4 pass the condition. Their sum is 6."),
    "code2": question("Easy", "Count unique letters", """seen = set()
for c in 'banana':
    seen.add(c)
print(len(seen))""", "3", "Adding the same element twice does not increase set size.",
        "The distinct letters are b, a and n, so the set has 3 elements."),
    "code3": question("Easy", "String slices", """word = 'planet'
print(word[1:5:2])""", "ln", "Start at index 1 and skip every other character.",
        "The stop index 5 is excluded. Positions 1 and 3 spell ln."),
    "code4": question("Easy", "Loop boundaries", """print(sum(range(2, 10, 3)))""",
        "15", "The upper bound is excluded.", "The range contains 2, 5 and 8. Their sum is 15."),
    "code5": question("Easy", "Lookup defaults", """scores = {'red': 7}
print(scores.get('blue', 4) + len(scores))""", "5", "Does get insert a missing key?",
        "The default is 4 and the dictionary still contains one entry. The result is 5."),
    "code6": question("Medium", "Shared lists", """a = [1, 2]
b = a
c = a[:]
b.append(3)
print(len(a) + len(c))""", "5", "Which assignment creates a copy?",
        "a and b share a list of length 3. The copy c keeps its two elements."),
    "code7": question("Medium", "Stack order", """stack = list('abc')
stack.append(stack.pop(0))
print(stack.pop() + stack.pop())""", "ac", "Move the first element to the end, then pop twice.",
        "The stack becomes b, c, a. Popping from the right yields a and then c."),
    "code8": question("Medium", "Frequency map", """freq = {}
for c in 'abacaba':
    freq[c] = freq.get(c, 0) + 1
print(freq['a'] - freq['b'])""", "2", "Tally the two letters separately.",
        "Four occurrences of a minus two occurrences of b gives 2."),
    "code9": question("Medium", "Short-circuit logic", """x = 0 or 5
y = x and 3
print(x * y)""", "15", "Python returns an operand for and and or.",
        "Zero is falsy, so x becomes 5. Five is truthy, so y becomes 3. Their product is 15."),
    "code10": question("Medium", "Pair sums", """seen = set()
pairs = 0
for x in [2, 7, 3, 6, 5]:
    if 9 - x in seen:
        pairs += 1
    seen.add(x)
print(pairs)""", "2", "Check for a complement among earlier values only.",
        "7 matches 2 and 6 matches 3. No earlier value pairs with 5."),
    "code11": question("Hard", "Binary search boundary", """a = [1, 3, 3, 5, 7]
lo, hi = 0, len(a)
while lo < hi:
    mid = (lo + hi) // 2
    if a[mid] <= 3:
        lo = mid + 1
    else:
        hi = mid
print(lo)""", "3", "An equal element moves the lower bound right.",
        "The midpoint indices are 2, 4 and 3. The bounds meet at 3, the first index above the target value."),
    "code12": question("Hard", "Sliding window", """a = [3, -2, 5, 1, 4]
s = best = sum(a[:3])
for i in range(3, len(a)):
    s += a[i] - a[i-3]
    best = max(best, s)
print(best)""", "10", "Track the sum of each block of three.",
        "The windows sum to 6, 4 and 10. The last one is largest."),
    "code13": question("Hard", "Recursive calls", """def count(n):
    if n <= 1:
        return 1
    return 1 + count(n-1) + count(n-2)
print(count(4))""", "9", "Write down count(0) through count(3) first.",
        "The sequence starts 1, 1, 3, 5. Adding the current call gives 1 + 5 + 3 = 9."),
    "code14": question("Hard", "Late binding", """funcs = [lambda: i for i in range(4)]
print(sum(f() for f in funcs))""", "12", "When do the functions read i?",
        "Each closure reads the same final value, 3. Four calls yield 12 in total."),
    "code15": question("Hard", "Prefix sums", """counts = {0: 1}
total = found = 0
for x in [1, -1, 1, -1]:
    total += x
    found += counts.get(total, 0)
    counts[total] = counts.get(total, 0) + 1
print(found)""", "4", "Each earlier equal prefix marks a zero-sum subarray.",
        "The running totals are 1, 0, 1, 0. Their earlier counts are 0, 1, 1, 2, giving 4.")
}


def questions(done):
    for key, entry in BANK.items():
        public = {k: v for k, v in entry.items() if k not in ("answer", "explanation")}
        if key in done:
            public["explanation"] = entry["explanation"]
        yield dict(id=key, **public)
