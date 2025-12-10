import sys
print(f"Argument count: {len(sys.argv)}")
for i, arg in enumerate(sys.argv):
    print(f"Arg {i}: {repr(arg)}")
    print(f"Arg {i} raw: {arg}")