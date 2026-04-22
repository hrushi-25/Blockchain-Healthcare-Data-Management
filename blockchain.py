"""
Simulated Blockchain for Healthcare Data Management.
Each medical record upload creates a block with SHA-256 hash integrity.
"""

import hashlib
import json
from datetime import datetime


class Block:
    """Represents a single block in the blockchain."""

    def __init__(self, index, timestamp, data, previous_hash):
        self.index = index
        self.timestamp = timestamp
        self.data = data
        self.previous_hash = previous_hash
        self.hash = self.calculate_hash()

    def calculate_hash(self):
        """Generate SHA-256 hash from index + previous_hash + timestamp + data."""
        block_string = f"{self.index}{self.previous_hash}{self.timestamp}{json.dumps(self.data, sort_keys=True)}"
        return hashlib.sha256(block_string.encode()).hexdigest()

    def to_dict(self):
        return {
            "index": self.index,
            "timestamp": self.timestamp,
            "data": self.data,
            "previous_hash": self.previous_hash,
            "hash": self.hash
        }

    @staticmethod
    def from_dict(d):
        block = Block(d["index"], d["timestamp"], d["data"], d["previous_hash"])
        block.hash = d["hash"]
        return block


class Blockchain:
    """Simplified blockchain for healthcare record integrity."""

    def __init__(self, db):
        self.db = db
        self.table = db.table("blockchain")
        if len(self.table) == 0:
            self._create_genesis_block()

    def _create_genesis_block(self):
        """Create the first block in the chain."""
        genesis = Block(0, datetime.utcnow().isoformat(), {"type": "genesis", "message": "Genesis Block"}, "0")
        self.table.insert(genesis.to_dict())

    def get_latest_block(self):
        """Get the most recent block."""
        all_blocks = self.table.all()
        if not all_blocks:
            self._create_genesis_block()
            all_blocks = self.table.all()
        latest = max(all_blocks, key=lambda b: b["index"])
        return Block.from_dict(latest)

    def add_block(self, data):
        """Add a new block with the given data."""
        latest = self.get_latest_block()
        new_block = Block(
            index=latest.index + 1,
            timestamp=datetime.utcnow().isoformat(),
            data=data,
            previous_hash=latest.hash
        )
        self.table.insert(new_block.to_dict())
        return new_block.to_dict()

    def get_chain(self):
        """Return the full chain sorted by index."""
        blocks = self.table.all()
        return sorted(blocks, key=lambda b: b["index"])

    def verify_chain(self):
        """Verify the integrity of the entire chain. Returns list of tampered blocks."""
        chain = self.get_chain()
        tampered = []

        for i, block_data in enumerate(chain):
            block = Block.from_dict(block_data)
            recalculated = block.calculate_hash()

            # Check if hash matches recalculation
            if block.hash != recalculated:
                tampered.append({
                    "index": block.index,
                    "reason": "Hash mismatch — block data tampered",
                    "expected": recalculated,
                    "actual": block.hash
                })

            # Check if previous_hash links correctly (skip genesis)
            if i > 0:
                prev_block = chain[i - 1]
                if block.previous_hash != prev_block["hash"]:
                    tampered.append({
                        "index": block.index,
                        "reason": "Previous hash link broken",
                        "expected": prev_block["hash"],
                        "actual": block.previous_hash
                    })

        return tampered
