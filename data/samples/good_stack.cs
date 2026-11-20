using System;
using System.Collections.Generic;

namespace Samples
{
    /// <summary>
    /// Стек с ограниченной ёмкостью.
    /// </summary>
    /// <typeparam name="T">Тип элементов.</typeparam>
    public sealed class BoundedStack<T>
    {
        private readonly List<T> items;
        private readonly int capacity;

        public BoundedStack(int capacity)
        {
            if (capacity <= 0)
            {
                throw new ArgumentOutOfRangeException(nameof(capacity));
            }

            this.capacity = capacity;
            this.items = new List<T>(capacity);
        }

        public int Count => this.items.Count;

        public bool IsFull => this.items.Count == this.capacity;

        public void Push(T item)
        {
            if (this.IsFull)
            {
                throw new InvalidOperationException("Stack is full.");
            }

            this.items.Add(item);
        }

        public T Pop()
        {
            if (this.items.Count == 0)
            {
                throw new InvalidOperationException("Stack is empty.");
            }

            var last = this.items[this.items.Count - 1];
            this.items.RemoveAt(this.items.Count - 1);
            return last;
        }
    }
}
